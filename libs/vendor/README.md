# Pinned browser libraries

These files are exact copies of the existing versioned CDN assets, now served from GyanGem so utility tools do not require external script or PDF worker requests. `manifest.json` records the original URLs, SHA-256 digests and SHA-384 integrity attributes. License notices are included beside the files (jQuery, pdf-lib, QR Code Generator: MIT; PDF.js: Apache-2.0).

PDF.js 3.11.174 is retained for compatibility with the original classic-script converter. The converter explicitly sets `isEvalSupported: false` on `getDocument()` as recommended by Mozilla's [GHSA-wgrm-67xf-hhpq](https://github.com/mozilla/pdf.js/security/advisories/GHSA-wgrm-67xf-hhpq). A migration to a supported patched PDF.js release should be treated as a separate compatibility-tested upgrade.

When upgrading a library, update its exact versioned filename, license, hashes, referencing HTML and browser tests together. Source maps are not needed to run the production tools.
