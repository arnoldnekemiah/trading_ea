/*
  Tiny helper for the product site. No dependencies.

  ============================================================
  RENAME THE PRODUCT HERE. These two constants are the master
  copy of the product name and of the EA file name.
  ============================================================
*/
(function () {
  "use strict";

  var PRODUCT_NAME = "Neketrader EA";
  var EA_FILE_NAME = "NeketraderEA.ex5";

  /*
    What this script does:
    1. Writes PRODUCT_NAME into every element marked data-product-name.
    2. Writes EA_FILE_NAME into every element marked data-ea-file.
    3. Appends PRODUCT_NAME to the page title.

    The pages still read correctly with JavaScript switched off: the header
    shows the fallback name written in the HTML (one place per page, marked
    with a comment), and the body text says "the EA".
  */

  function fill(attribute, value) {
    var nodes = document.querySelectorAll("[" + attribute + "]");
    for (var i = 0; i < nodes.length; i += 1) {
      nodes[i].textContent = value;
    }
  }

  fill("data-product-name", PRODUCT_NAME);
  fill("data-ea-file", EA_FILE_NAME);

  if (document.title.indexOf(PRODUCT_NAME) === -1) {
    document.title = document.title + " | " + PRODUCT_NAME;
  }
})();
