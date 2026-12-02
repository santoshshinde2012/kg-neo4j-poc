# Document types

What the corpus layer reads, how, and where it stops. Every file goes through the front door, then one reader for its
true type turns it into typed blocks (paragraph, heading, list, table, figure, form field, comment, note, tracked
change, equation, code, header, footer) with file, page, box (where on the page), parser and a confidence where the text
came from a picture. The blocks become sections, chunks and Table, Figure and Form nodes. See
[stage-checklist.md](stage-checklist.md) for the code, command and test behind each box.

Try it on the sample folder (it holds one file of every type, including a mixed PDF with text, a table, a chart picture
and a scanned page):

```bash
./run.sh docs ingest data/docint/types
./run.sh docs show --doc VENDOR-RISK-REVIEW@1
```

## The front door

| Step | What it does | Where |
|---|---|---|
| True file type | Reads the first bytes and the ZIP contents, not the extension. A PDF named `.png` is read as a PDF and the mismatch is noted. | `src/kg_poc/docint/frontdoor/types.py` |
| Size limit | Stops files over the limit (50 MB by default) before any reader opens them. | `src/kg_poc/docint/frontdoor/checks.py` |
| Malware signatures | Stops the EICAR test string, executables, PDFs with JavaScript or launch actions, Office files with macros, and programs inside archives. A real scanner such as ClamAV is a deployment choice; this is a local signature check. | `src/kg_poc/docint/frontdoor/checks.py` |
| Password protection | Stops encrypted PDF, Office and ZIP files with a clear reason instead of a parse error. | `src/kg_poc/docint/frontdoor/checks.py` |
| Duplicates | A file with the same hash as one already read goes to review, and so does a second file that would get the same document id and version. | `src/kg_poc/docint/pipeline.py` |
| Archives | A ZIP is opened safely (no paths outside the folder, a file count limit, a size limit and a compression-ratio limit); each inner file goes back through the front door as a child of the archive. Archives inside archives stop at three levels. | `src/kg_poc/docint/archive.py` |
| Isolation | Each read runs in a child process with a wall-clock limit (`KG_READ_GUARD=process`, the default), so one hostile or broken file fails alone. | `src/kg_poc/adapters/docint/process_guard.py` |

Anything the door or a reader cannot handle goes to the review queue with the reason; the rest of the batch carries on.
Legacy `.doc`, `.xls` and `.ppt` are converted to the current format first when a converter is installed: `textutil` on macOS handles `.doc`, LibreOffice handles all three. The result carries a "converted from .doc" warning because formatting may differ. With no converter the file goes to review and the reason says which one to install (`src/kg_poc/docint/readers/legacy.py`).

## Support matrix

`yes` means the element is read and tested; `partial` means it is read with a stated limit; `no` means it is not read
(the file still loads, and the review queue says what was skipped); `n/a` means the type has no such element.

| Element | PDF | DOCX | PPTX | XLSX | ODT | EPUB and HTML | Markdown and text | CSV, JSON, XML | Images |
|---|---|---|---|---|---|---|---|---|---|
| Text | yes | yes | yes | yes | yes | yes | yes | yes | yes (OCR) |
| Headings and layout | yes (font size) | yes (styles) | yes (title) | sheet name | yes | yes | yes | n/a | no |
| Lists | yes | yes | yes | n/a | yes | yes | yes | n/a | no |
| Tables | partial (aligned text) | yes | yes | yes | yes | yes (merged cells) | yes (pipe tables) | yes | no |
| Embedded pictures | yes (with box) | yes (alt text) | yes (alt text) | yes (alt text) | yes (alt text) | yes (alt text) | no | n/a | n/a |
| Charts and graphs | partial (picture) | yes (data) | yes (data) | yes (data) | no | n/a | n/a | n/a | partial (picture) |
| Diagrams | no | no | partial (text) | n/a | no | no | no | n/a | partial (OCR text) |
| Scanned pages | yes (per page, OCR) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | yes (OCR) |
| Multi-column layout | partial (two columns) | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no |
| Headers and footers | yes | yes | yes (footer text) | n/a | yes | yes | n/a | n/a | n/a |
| Forms | yes (fields and values) | no | n/a | n/a | n/a | yes (inputs) | n/a | n/a | n/a |
| Comments and notes | no | yes | yes (speaker notes) | yes (cell comments) | yes | yes (HTML comments) | n/a | n/a | n/a |
| Tracked changes | n/a | yes (deletions kept, hidden) | n/a | n/a | no | n/a | n/a | n/a | n/a |
| Equations | no | yes | no | n/a | no | no | yes | n/a | no |
| Hidden content | no | yes (labeled hidden) | yes (hidden slides) | yes (sheets and rows) | no | yes (hidden elements) | n/a | n/a | n/a |
| Handwriting and stamps | no | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no |

Hidden content (hidden text, hidden slides, hidden sheets, speaker notes, comments, tracked deletions, HTML elements
hidden by style) is kept and labeled hidden on the block, the chunk and the node, so an answer can leave it out and a
prompt-injection check can find it.

## How each type is read

| Type | Reader | Library | Notes | Test |
|---|---|---|---|---|
| PDF | `PdfBlockReader`, a list of element extractors | pypdf, Pillow | Text and font size from the text layer; tables from aligned columns; pictures with their box; a page with almost no text and a full-page picture is a scan; AcroForm fields; headers and footers that repeat at the page edge go to metadata; a table that continues with its header repeated is one table. | `tests/unit/test_docint_pdf.py` |
| DOCX | `DocxReader` | standard library (zip, XML) | Heading styles, lists, merged cells, tracked deletions, hidden text, comments, footnotes, equations, text boxes, charts with their cached data. | `tests/unit/test_docint_office_readers.py` |
| PPTX | `PptxReader` | standard library | One page per slide, shape boxes, speaker notes and hidden slides labeled hidden, charts with data, diagram text. | `tests/unit/test_docint_office_readers.py` |
| XLSX | `XlsxReader` | standard library | One table per sheet, merged cells filled in, formulas kept with their last values, hidden sheets and rows labeled hidden. | `tests/unit/test_docint_office_readers.py` |
| ODT, EPUB | `OdtReader`, `EpubReader` | standard library | EPUB pages follow the spine and are read as HTML. | `tests/unit/test_docint_office_readers.py` |
| HTML | `HtmlReader` | standard library | Scripts and styles are never read; navigation, headers and footers become metadata; merged cells are expanded. | `tests/unit/test_docint_text_readers.py` |
| Markdown, text, RTF | `MarkdownBlockReader`, `TextBlockReader`, `RtfReader` | standard library | Headings guessed from numbering, capitals and underlines in plain text. | `tests/unit/test_docint_text_readers.py` |
| CSV, TSV, JSON, XML | `DelimitedTableReader`, `JsonReader`, `XmlReader` | standard library | The whole table is kept as data; search sees a summary of the first 12 rows. XML with a DTD or entities is refused. | `tests/unit/test_docint_text_readers.py` |
| PNG, JPEG, GIF | `ImageReader` | Pillow, an OCR engine | A page of text becomes paragraphs; a chart becomes data points when it can be read; anything else becomes a picture block. | `tests/unit/test_docint_pdf.py` |

## Pictures, scans and charts

Text in a picture comes from an OCR engine chosen by `KG_OCR`: `tesseract` (the command line tool), `apple-vision` (the
macOS Vision framework through a small Swift program that is compiled once), or `none`. With `auto` the first engine
that can run here is used (Apple Vision, then Tesseract). On the sample chart Tesseract read "4.5" as "45" and
lost the values, while Apple Vision kept them, so check a chart's caption against the image. With no engine, or when the engine fails or runs past its time limit (Tesseract 120 seconds,
Apple Vision 300 seconds), the picture is kept, a warning names the page, and the page goes to the review queue;
nothing is guessed.

- Every OCR block carries a confidence from 0 to 1. A page whose mean confidence is below 0.6 is flagged as a weak
  scan.
- Each chunk keeps that confidence (weighted by words; typed text counts as 1.0), so an answer that cites text read with
  a confidence below 0.8 says the page was read from a picture. `./run.sh docs ocr-quality` scores every stored page that
  has OCR text and marks the pages below 0.6 (`--below` to change it) for a check against the page image; `--strict`
  exits 1 when any page is below, for a scheduled check.
- Scanned or digital is decided per page, not per file.
- Optionally a local vision-language model reads scanned pages and pictures (`KG_PAGE_VLM`, for example
  `qwen2.5vl:3b`). It keeps reading order across columns and reads print that line OCR breaks, but it can make text up
  and gives no boxes, so the OCR engine still reads the same picture and checks it: each model line's confidence is the
  share of its words OCR also saw, a line with less than a third of its words seen is dropped, and its box comes from
  the OCR line it matches. With no OCR engine the lines are kept at 0.6, so the page is flagged for review. A failed
  call or an unreadable reply falls back to the OCR lines. On the one-PDF sample with `qwen2.5vl:3b` and Apple Vision,
  every model line was supported (mean support 0.93 to 1.00, no fallbacks); on the two-column page it gave 5 whole
  paragraphs in column order where OCR gave 14 broken lines; it took about 20 seconds a page against about 1 second for
  OCR, so it stays off by default.
- A chart in a picture goes through a chain of readers. If `KG_VISION_MODEL` names a local Ollama vision model, it reads
  the chart first and its numbers are checked against the numbers OCR can see (confidence 0.9 when every number matches,
  0.5 when they could not be checked). Then OCR pairing matches each printed number with the label under or beside it.
  If neither can read it, the picture is kept with the text found in it and no invented numbers.
- Charts inside Word, PowerPoint and Excel files are not pictures: their data is read straight from the file.

## Limits

- No OCR engine or vision model ships with the project. On a Mac, `apple-vision` works with the Xcode tools installed;
  elsewhere install `tesseract`. The numbers in a chart picture are read only when they are printed on it.
- Tables drawn only with ruled lines and no aligned text, cells that wrap onto a second line, charts drawn as vector
  graphics (their labels come out as plain text), equations in PDF (DOCX, PPTX, HTML and Markdown equations are read), handwriting and stamps are not read.
- Layout models such as Docling and page-image retrieval such as ColPali are good first tools to try when the support
  matrix is not enough; the reader list is open, so one can be added as another reader without touching the others.
- Legacy Office formats need `textutil` (macOS, `.doc` only) or LibreOffice; `.doc`, `.xls` and `.ppt` conversion with LibreOffice is exercised for real in `tests/unit/test_real_tools.py` (skipped when `soffice` is missing); the fake-runner test covers the argument list.

## Add a type

Write a reader with `name`, `file_types` and `read(path)` returning a `ReadResult`, and add it to
`DEFAULT_BLOCK_READERS` in `src/kg_poc/wiring/docint_ingest.py`. The front door finds the type; the registry picks the reader;
nothing else changes.
