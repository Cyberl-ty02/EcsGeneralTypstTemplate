# Changelog

Notable changes to Quiet Quill are recorded here. Typst Universe package versions
and GitHub source releases describe the same template implementation.

## 0.2.0 - 2026-12-01

### Published

- Added the `quiet-quill:0.2.0` Typst Universe package and `typst init` scaffold.
- Declared Typst 0.15.0 as the minimum compiler version; verified with 0.15.0
  and 0.15.1.
- Retained the standalone GitHub source example and its anonymous build.

### Layout and API

- Added optional `abbreviations`, `symbols` and `glossary` content.
- Added validated `frontmatter-order` and clearer configurable contents depth.
- Added caller-resolved bibliography paths and selectable citation styles.
- Kept configurable figure/table lists, equations, multi-page tables, appendices,
  Roman/Arabic page numbering and linked cross-references.
- Preserved the existing `dissertation` public entrypoint while keeping internal
  defaults and helpers private.

### Distribution and validation

- Added `quiet-quill` package metadata, versioned imports and a generated preview
  thumbnail.
- Split the package implementation under MIT from the editable `template/`
  scaffold under MIT-0, with an explicit third-party notice.
- Added isolated initialization, package validation and synthetic long-document
  checks, including anonymous-output canaries.
- Documented anonymous-mode limits and avoided claims of institutional format or
  accessibility certification.

## 0.1.0

- First standalone generic Typst dissertation and report template.
