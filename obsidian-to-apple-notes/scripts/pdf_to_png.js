// pdf_to_png.js - render each page of a PDF to a PNG using PDFKit.
//
// Notes will not take a PDF through the clipboard path, so PDFs are embedded as
// page images instead. This exists so the skill does not depend on poppler
// (pdftoppm) being installed; it uses frameworks that ship with macOS.
//
// Usage: osascript -l JavaScript pdf_to_png.js <src.pdf> <dest-prefix> [maxPages]
// Writes <dest-prefix>-01.png, <dest-prefix>-02.png, ...

ObjC.import('Quartz');
ObjC.import('AppKit');

function run(argv) {
  var src = argv[0];
  var prefix = argv[1];
  var maxPages = parseInt(argv[2] || '40', 10);
  var scale = 2.0;

  var doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(src));
  if (!doc || doc.isNil()) { return 'ERR: could not open pdf'; }

  var count = Math.min(doc.pageCount, maxPages);
  var written = 0;

  for (var i = 0; i < count; i++) {
    var page = doc.pageAtIndex(i);
    var bounds = page.boundsForBox($.kPDFDisplayBoxMediaBox);
    var size = $.NSMakeSize(bounds.size.width * scale, bounds.size.height * scale);

    var img = page.thumbnailOfSizeForBox(size, $.kPDFDisplayBoxMediaBox);
    if (!img || img.isNil()) { continue; }

    var rep = $.NSBitmapImageRep.imageRepWithData(img.TIFFRepresentation);
    if (!rep || rep.isNil()) { continue; }

    // 4 is NSBitmapImageFileTypePNG
    var png = rep.representationUsingTypeProperties(4, $());
    if (!png || png.isNil()) { continue; }

    var name = prefix + '-' + (i + 1 < 10 ? '0' : '') + (i + 1) + '.png';
    if (png.writeToFileAtomically(name, true)) { written++; }
  }
  return written > 0 ? 'OK pages=' + written : 'ERR: no pages rendered';
}
