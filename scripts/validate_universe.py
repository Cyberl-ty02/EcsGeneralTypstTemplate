"""Validate an isolated local preview install, initialization and package scope.

Requires Python 3.11+, pypdf from requirements.txt and Typst 0.15.1.
No network, remote Git operations or global package-cache changes are performed.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from pypdf import PdfReader

import validate as legacy
from prepare_universe import ROOT, export_package


def command(args, *, expected_error=None):
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8")
    if expected_error:
        legacy.check(result.returncode != 0 and expected_error in result.stderr, result.stderr)
    else:
        # `typst init` writes its successful project instructions to stderr.
        legacy.check(result.returncode == 0, result.stderr)
        if args[:2] == ["typst", "compile"]:
            legacy.check(not result.stderr.strip(), result.stderr)
    return result


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def png_info(path):
    data = path.read_bytes()
    legacy.check(data[:8] == b"\x89PNG\r\n\x1a\n", "Thumbnail is not PNG")
    width, height = struct.unpack(">II", data[16:24])
    offset, chunks = 8, []
    while offset + 12 <= len(data):
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        chunks.append(data[offset + 4:offset + 8].decode("ascii"))
        offset += length + 12
    legacy.check(max(width, height) >= 1080, "Thumbnail edge is too short")
    legacy.check(len(data) <= 3 * 1024 * 1024, "Thumbnail exceeds 3MiB")
    legacy.check(not ({"tEXt", "iTXt", "zTXt", "eXIf"} & set(chunks)), "Unexpected image metadata")
    return {"width": width, "height": height, "bytes": len(data), "chunks": chunks, "sha256": sha(path)}


def run():
    metadata = tomllib.loads((ROOT / "typst.toml").read_text(encoding="utf-8"))
    package = metadata["package"]
    scaffold = metadata["template"]
    name, version = package["name"], package["version"]
    spec = f"@preview/{name}:{version}"
    legacy.check(name == "quiet-quill" and version == "0.2.0", "Unexpected candidate identity")
    legacy.check(package["license"] == "MIT AND MIT-0", "Licence split changed")
    legacy.check(package["categories"] == ["thesis", "report"], "Unexpected categories")
    legacy.check(package["entrypoint"] == "lib.typ" and scaffold["path"] == "template", "Wrong entrypoints")
    legacy.check(spec in (ROOT / "template/main.typ").read_text(encoding="utf-8"), "Missing versioned import")
    for source in (ROOT / "template").rglob("*.typ"):
        text = source.read_text(encoding="utf-8")
        legacy.check('../lib.typ' not in text and '../template.typ' not in text, "Parent library import remains")

    output_root = ROOT / "build/universe-validation"
    output_root.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run-", dir=output_root))
    store = work / "local-packages"
    install = store / "preview" / name / version
    export_package(install, bootstrap=True)
    project = work / "initialized"
    command(["typst", "init", "--package-path", str(store), spec, str(project)])
    expected_files = {p.relative_to(ROOT / "template").as_posix() for p in (ROOT / "template").rglob("*") if p.is_file()}
    actual_files = {p.relative_to(project).as_posix() for p in project.rglob("*") if p.is_file()}
    legacy.check(expected_files == actual_files, "Initialized project differs from scaffold")
    for relative in expected_files:
        legacy.check((project / relative).read_bytes() == (ROOT / "template" / relative).read_bytes(), "Init modified a scaffold file")
    initial_hashes = {n: sha(project / n) for n in sorted(expected_files)}

    def compile_pdf(source, target, *, anonymous=False, expected_error=None, package_store=store):
        args = ["typst", "compile", "--root", str(source.parent), "--package-path", str(package_store),
                "--ignore-system-fonts", "--creation-timestamp", "0", "--diagnostic-format", "short"]
        if anonymous:
            args += ["--input", "anonymous=true"]
        command(args + [str(source), str(target)], expected_error=expected_error)

    results = {"spec": spec, "typst": subprocess.check_output(["typst", "--version"], text=True).strip(),
               "initialized_files": sorted(actual_files), "initial_scaffold_hashes": initial_hashes,
               "package_path_isolated": True, "checks": {}}
    for mode in ("normal", "anonymous"):
        first, second = work / f"{mode}-1.pdf", work / f"{mode}-2.pdf"
        compile_pdf(project / "main.typ", first, anonymous=mode == "anonymous")
        compile_pdf(project / "main.typ", second, anonymous=mode == "anonymous")
        legacy.check(sha(first) == sha(second), "Package repeat build is not identical")
        reader = PdfReader(first)
        text = legacy.all_text(reader)
        legacy.check(len(reader.pages) == (11 if mode == "normal" else 10), "Unexpected initialized sample pages")
        legacy.check(reader.page_labels[0] == "" and reader.page_labels[1] == "i", "Wrong front matter labels")
        _, body = legacy.page_with(reader, "1 Introduction")
        legacy.check(body.rstrip().endswith("\n1"), "First body number hidden")
        for term in ("Table 1", "Figure 1", "Equation 1", "Appendix A", "Manning", "Robertson"):
            legacy.check(term in text, "Missing package sample reference: " + term)
        if mode == "anonymous":
            blob = text + "\n".join(legacy.decoded_objects(reader))
            for token in ("Alex Example", "Example Institute", "Dr Morgan Example", "mailto:",
                          "author@example.invalid", "Example Acknowledgement Team"):
                legacy.check(token not in blob, "Anonymous initialized identity remains")
            legacy.check(not reader.metadata.get("/Author") and not reader.metadata.get("/Keywords"), "Identity metadata remains")
        results["checks"][mode] = {"pages": len(reader.pages), "repeat_identical": True,
                                   "sha256": sha(first), "metadata": dict(reader.metadata or {}),
                                   "links": legacy.linked_pages(reader), "fonts": legacy.embedded_fonts(reader)}

    # Render the actual initialized first page before any user-content mutation.
    legacy.check(all(sha(project / n) == h for n, h in initial_hashes.items()), "Scaffold changed before rendering")
    thumbnail = work / "initialized-cover.png"
    command(["typst", "compile", "--root", str(project), "--package-path", str(store),
             "--ignore-system-fonts", "--creation-timestamp", "0", "--format", "png", "--pages", "1",
             "--ppi", "250", str(project / "main.typ"), str(thumbnail)])
    results["thumbnail"] = png_info(thumbnail)
    shutil.copyfile(thumbnail, ROOT / "thumbnail.png")
    results["thumbnail"]["source"] = "Unmodified typst init project, physical page 1, 250ppi"

    # Modify only the initialized caller's configuration, then restore it.
    configuration = project / "config.typ"
    original_config = configuration.read_text(encoding="utf-8")
    edited_config = original_config.replace(
        'title: "A Small Study of Information Retrieval on a Synthetic Document Collection"',
        'title: "Edited Synthetic Caller Configuration"',
    ).replace('#let abbreviations = none', '#let abbreviations = [ / CT: Caller test. ]')
    edited_config = edited_config.replace('  contents-depth: 3,',
        '  contents-depth: 3,\n  frontmatter-order: ("declaration", "abstract", "acknowledgements"),')
    configuration.write_text(edited_config, encoding="utf-8")
    for mode in (False, True):
        target = work / ("edited-anonymous.pdf" if mode else "edited-normal.pdf")
        compile_pdf(project / "main.typ", target, anonymous=mode)
        reader = PdfReader(target)
        text = legacy.all_text(reader)
        legacy.check(reader.metadata.get("/Title") == "Edited Synthetic Caller Configuration", "Caller title edit ignored")
        legacy.check("List of Abbreviations" in text and "Caller test" in text, "Caller list edit ignored")
        legacy.linked_pages(reader)
    configuration.write_text(original_config, encoding="utf-8")
    results["checks"]["user_configuration"] = "PASS: edited title, front order and abbreviation content compile normally and anonymously"

    # Both README Typst snippets must compile with the full package specification.
    snippets = re.findall(r"```typst\n(.*?)\n```", (ROOT / "README.md").read_text(encoding="utf-8"), re.S)
    for number, snippet in enumerate(snippets, 1):
        legacy.check(spec in snippet, "README snippet has a stale import")
        source = project / f"readme-{number}.typ"
        source.write_text(snippet, encoding="utf-8")
        compile_pdf(source, work / f"readme-{number}.pdf")
    results["checks"]["readme_examples"] = len(snippets)

    # Use the existing synthetic stress and canary designs through the actual package.
    legacy_stress = ROOT / "build/validation/stress.typ"
    if not legacy_stress.exists():
        legacy.run()
    for fixture_name in ("stress", "identity", "empty", "alternate"):
        text = (ROOT / "build/validation" / (fixture_name + ".typ")).read_text(encoding="utf-8")
        text = text.replace('#import "../../template.typ": dissertation', f'#import "{spec}": dissertation', 1)
        source = project / (fixture_name + ".typ")
        source.write_text(text, encoding="utf-8")
        target = work / (fixture_name + ".pdf")
        compile_pdf(source, target)
        reader = PdfReader(target)
        if fixture_name == "stress":
            pages = [p.extract_text() for p in reader.pages]
            text = "\n".join(pages)
            for n in range(1, 131):
                legacy.check(re.search(rf"Row\s+{n}\b", text), f"Package lost long-table row {n}")
            legacy.check(sum("Synthetic row" in p for p in pages) >= 2, "No repeated package table headers")
            legacy.check(len(reader.pages) == 23 and "APPENDIX_END_724" in text, "Package stress layout changed")
            results["checks"]["stress"] = {"pages": len(reader.pages), "rows": 130, "links": legacy.linked_pages(reader)}
        if fixture_name == "identity":
            anonymous = work / "identity-anonymous.pdf"
            compile_pdf(source, anonymous, anonymous=True)
            normal_blob = legacy.all_text(reader) + "\n".join(legacy.decoded_objects(reader))
            anon_reader = PdfReader(anonymous)
            anonymous_blob = legacy.all_text(anon_reader) + "\n".join(legacy.decoded_objects(anon_reader))
            tokens = ("IDENTITY_AUTHOR_9F72", "identity9f72@example.invalid", "IDENTITY_INSTITUTE_9F72",
                      "IDENTITY_PROGRAMME_9F72", "IDENTITY_SUPERVISOR_9F72", "IDENTITY_KEYWORD_9F72",
                      "IDENTITY_ACK_9F72", "IDENTITY_DECLARATION_9F72")
            legacy.check(all(t in normal_blob and t not in anonymous_blob for t in tokens), "Package identity canary failed")
            results["checks"]["identity_canaries"] = "8 normal-only markers; no anonymous remnants"
        if fixture_name == "empty":
            legacy.check(len(reader.pages) == 2, "Package empty sections produced pages")
        if fixture_name == "alternate":
            legacy.check(abs(float(reader.pages[0].mediabox.width) - 419.53) < 1, "Package A5 configuration ignored")

    # A path created by the user must read the user's edited bibliography, not package data.
    bibliography = project / "references.bib"
    bibliography.write_text(bibliography.read_text(encoding="utf-8") + '\n@book{boundary2026, author={Example, Boundary}, title={User Bibliography Boundary Marker}, year={2026}, publisher={Synthetic Publisher}}\n', encoding="utf-8")
    main = project / "main.typ"
    main.write_text(main.read_text(encoding="utf-8") + '\nAdditional synthetic citation: @boundary2026.\n', encoding="utf-8")
    compile_pdf(main, work / "user-bibliography.pdf")
    legacy.check("User Bibliography Boundary Marker" in legacy.all_text(PdfReader(work / "user-bibliography.pdf")), "Bibliography resolved into the package instead of the user project")
    results["checks"]["user_bibliography_path"] = "PASS: an added user-only record is cited and rendered"

    exports = project / "private-export.typ"
    exports.write_text(f'#import "{spec}" as package\n#package.defaults', encoding="utf-8")
    compile_pdf(exports, work / "private-export.pdf", expected_error="defaults")
    results["checks"]["public_export_boundary"] = "Only dissertation is exported; defaults inaccessible"

    # Universe excludes the preview image from runtime archives: initialization must still work.
    runtime_store = work / "runtime-packages"
    runtime = runtime_store / "preview" / name / version
    export_package(runtime, bootstrap=True)
    runtime_project = work / "runtime-initialized"
    command(["typst", "init", "--package-path", str(runtime_store), spec, str(runtime_project)])
    compile_pdf(runtime_project / "main.typ", work / "runtime-no-thumbnail.pdf", package_store=runtime_store)
    results["checks"]["runtime_without_thumbnail"] = "PASS"
    results["status"] = "PASS"
    results["local_output_directory"] = work.relative_to(ROOT).as_posix()
    (output_root / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run()
