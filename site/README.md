# Product website (static)

Hand-written HTML, one CSS file and one tiny JavaScript file. No build step, no framework, no external scripts or
fonts. It can be uploaded as it is to any static host.

| File | What it is |
|---|---|
| `index.html` | Product page: what it is, who it is for, how it works, what it does not do, evidence |
| `install.html` | Install guide for Windows and Mac |
| `risk.html` | Risk disclosure (draft, needs the lawyer's review) |
| `buy.html` | Trial, licence and purchase page (pricing and payment are placeholders) |
| `styles.css` | The one shared stylesheet (light and dark follow the visitor's system setting) |
| `site.js` | Holds the product name and the EA file name, and writes them into the pages |

## Preview locally

From this folder:

```
python3 -m http.server
```

Then open <http://localhost:8000/> in a browser. Stop the server with Ctrl+C.

## Where to rename the product

"Neketrader EA" is a working name (PRD open decision D6).

1. **`site.js`**: change `PRODUCT_NAME` and `EA_FILE_NAME` at the top of the file. This is the master copy. It
   fills the header, the page titles and the product name in the text of every page.
2. **Each HTML page, one place**: the header brand link, marked with the comment `PRODUCT NAME FALLBACK`. This
   is what visitors see if JavaScript is switched off. A comment at the top of each page says the same.
3. **`install.html`, one more place**: the file name, marked with the comment `EA FILE NAME FALLBACK`.
4. This README.

Everywhere else the pages say "the EA", so nothing else needs to change. To check, search the folder for the old
name: it should appear only in the places listed above.

## Content rules (from the PRD, section 4 and section 12)

Keep these true whenever the pages are edited:

- No promise or suggestion of profit anywhere.
- No performance claims beyond the dated results table and its method.
- No testimonials, user counts, awards or statistics unless they are real and can be shown.
- Every page footer links the risk disclosure and carries the one-line risk warning.
- The results table and the gate table on `index.html` must match the PRD (sections 1 and 9.3) or the latest
  published, dated test report.

## Placeholders to fill before launch

Every placeholder in the HTML carries a `data-todo` attribute and shows on the page in a dashed box. To list them
all: search the folder for `data-todo`.

- [ ] **Vendor details** (`data-todo="vendor-details"`, footer of all four pages): legal name, country, contact
      address.
- [ ] **Regulatory status** (`data-todo="regulatory-status"`, `risk.html` section 8): marked "TODO for the
      owner's lawyer". To be confirmed with legal advice, starting with Uganda's Capital Markets Authority. Do
      not publish the page with this block as it is.
- [ ] **Risk disclosure version and date** (`data-todo="risk-review-date"`, `risk.html`): fill in after the
      lawyer has reviewed the whole page.
- [ ] **Test report link** (`data-todo="test-report-link"`, `index.html` Evidence): link to the full dated test
      report and its method.
- [ ] **Screenshots** (`data-todo="screenshot"`, `install.html`, 10 boxes): replace each box with an image
      (`<img src="..." alt="...">` with a real description), ideally one for Windows and one for Mac.
- [ ] **Licence server URL** (`data-todo="licence-server-url"`, `install.html` step 7).
- [ ] **Support contact** (`data-todo="support-contact"`, `install.html` and `risk.html`).
- [ ] **Pricing** (`data-todo="pricing"`, `buy.html`): marked "pricing to be decided" (PRD open decision D3
      recommends a subscription).
- [ ] **Number of account logins per licence** (`data-todo="licence-account-count"`, `buy.html`).
- [ ] **Support response time** (`data-todo="support-response-time"`, `buy.html`).
- [ ] **Payment and sales contact** (`data-todo="payment-and-contact"`, `buy.html`): sales channel (PRD open
      decision D2), how to pay, how the key is delivered. There is no payment integration.
- [ ] **Refund policy** (`data-todo="refund-policy"`, `buy.html`).
- [ ] **Terms of sale** (`data-todo="terms-of-sale"`, `buy.html`).

## Check against the finished product before launch

The pages describe the product as the PRD specifies it. Before launch, check each of these against the released
build and correct the page where they differ:

- [ ] Follow `install.html` from start to finish on a clean Windows machine and a clean Mac (PRD phase 9). Menu
      names, the preset folder, the licence key field and the panel buttons are written from the PRD and from
      standard MetaTrader 5 menus, not from the finished EA.
- [ ] The statement in `install.html` that MetaQuotes' built-in hosting has no screen, so Approve mode needs a
      VPS, has not been tested with this EA.
- [ ] Behaviour after a terminal restart (PRD open decision D1): the guide says the EA returns to the last mode
      chosen.
- [ ] The default numbers quoted (0.5% risk per trade, 2% daily loss limit, 10% drawdown limit, 4 open trades,
      1 trade per symbol per day, 5 minute approval limit, 72 hours without the licence server).
- [ ] "Updates while your licence is valid" on `buy.html` matches the pricing model finally chosen.
- [ ] The Evidence section: update the results table, its data period and the statement that no engine passes
      the gate only from a published, dated test report (PRD section 12).
- [ ] The whole of `risk.html`, and the wording of the footer risk warning, reviewed by the lawyer.
