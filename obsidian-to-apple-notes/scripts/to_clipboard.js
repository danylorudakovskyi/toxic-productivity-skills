// to_clipboard.js - turn an HTML file into RTFD on the clipboard.
//
// This is the step that makes images work. NSAttributedString's HTML reader
// decodes `data:` URIs into real text attachments, and RTFD is the pasteboard
// flavour Notes accepts with those attachments intact. Handing the same HTML to
// Notes through AppleScript's `body` property, or through Notes' own importers,
// loses the image data - see references/why-this-approach.md.
//
// Usage: osascript -l JavaScript to_clipboard.js <html-file> [<base-url-dir>]

ObjC.import('AppKit');
ObjC.import('Foundation');

function run(argv) {
  var path = argv[0];
  if (!path) { return 'ERR: no input file'; }

  var data = $.NSData.dataWithContentsOfFile(path);
  if (!data) { return 'ERR: could not read ' + path; }

  // CharacterEncoding 4 is NSUTF8StringEncoding. Without it (and without a
  // <meta charset> in the document) the reader falls back to Latin-1 and
  // apostrophes, dashes and any non-Latin script come out as mojibake.
  var opts = $({
    DocumentType: 'NSHTML',
    CharacterEncoding: 4,
    BaseURL: $.NSURL.fileURLWithPath(argv[1] || '/tmp')
  });

  var astr = $.NSAttributedString.alloc
              .initWithDataOptionsDocumentAttributesError(data, opts, null, null);
  if (!astr) {
    astr = $.NSAttributedString.alloc
            .initWithHTMLBaseURLDocumentAttributes(
              data, $.NSURL.fileURLWithPath(argv[1] || '/tmp'), null);
  }
  if (!astr) { return 'ERR: html could not be parsed'; }

  var rtfd = astr.RTFDFromRangeDocumentAttributes($.NSMakeRange(0, astr.length), $());
  if (!rtfd) { return 'ERR: could not build RTFD'; }

  var pb = $.NSPasteboard.generalPasteboard;
  pb.clearContents;
  var ok = pb.setDataForType(rtfd, 'com.apple.flat-rtfd');
  return 'OK chars=' + astr.length + ' rtfdBytes=' + rtfd.length + ' set=' + ok;
}
