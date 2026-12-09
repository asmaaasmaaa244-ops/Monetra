# Monetra — Frontend Edition (Track · Plan · Grow)

Monetra (Dollar green theme: #2E7D32 / #1B5E20 / #E8F5E9) is a responsive, frontend-only personal finance tracker built with HTML, CSS, Bootstrap 5, Vanilla JavaScript and Chart.js.

## Run locally

1. Extract the ZIP file.
2. Open the `tracking-money` folder.
3. Start a simple local server in that folder, for example:

   ```bash
   python -m http.server 8000
   ```

4. Visit `http://localhost:8000` in your browser.

The interface loads Bootstrap, Bootstrap Icons, fonts and Chart.js from public CDNs, so an internet connection is needed for those visual dependencies. The core transaction and budgeting logic runs in the browser.

## Brand & auth screens

- `assets/logo-mark.svg` — the Monetra logo mark (M ribbon + coin). Used in the sidebar, auth header, mobile header and as the favicon. The wordmark and tagline are live text (Lexend).
- `assets/hero.svg` — phone / wallet / coins illustration on the auth pages.
- `index.html` — Sign In. `register.html` — Create Account (matches the provided design). Both support English/Arabic (RTL), light/dark mode and are responsive. Styles live in `css/auth.css`.
- Register validates name, email, password (min 8 chars), matching confirmation and the terms checkbox. Passwords are stored as a salted SHA-256 hash (old plain-text demo accounts are upgraded on next sign-in). This is still a local demo, not real authentication.
- Google / Apple / Microsoft buttons are visual only (they show a "not connected" notice). The Terms / Privacy links open placeholder text — replace it before launch.

## Included pages and features

- **Dashboard:** summary cards with month-over-month change, money-flow bars, spending donut, budget alerts, suggested financial split, profile tips, recent transactions and saving-goal progress.
- **Transactions:** create, edit and delete income/expense entries; automatic category detection; wallet selection; search and date/category/type filters.
- **Recurring transactions:** create weekly/monthly expense rules and manually add entries that are due.
- **Budgets & goals:** category-level monthly limits, 80%/100% budget alerts, saving goals, edits and contributions.
- **Reports:** spending-by-category and income-vs-expense charts, CSV export and print-to-PDF.
- **My Tools:** student allowance and bill splitting, household Gam3eya calculator, freelancer reserve calculator, business profit calculator, and manual currency conversion helper.
- **Account:** profile selection, light/dark mode, English/Arabic switch, wallets, demo bank connection, demo subscription and logout.

## Preferences and data

- Light/Dark theme and English/Arabic language are independently switchable and saved in `localStorage`.
- Arabic mode uses RTL layout.
- Transaction data is stored under the existing `tm` localStorage key to preserve compatible data from the previous project version.
- Theme and language preferences are stored under `tm_preferences`.

## Important frontend-only limitations

- There is no backend, database server, or API integration.
- Data is stored only in the current browser/device. Clearing browser storage removes it.
- Sign in / register is a local demonstration only; it is **not secure authentication** and must not be used for real accounts or passwords.
- Bank connection, subscription upgrade/payment, and exchange-rate values are demonstrations/manual inputs only. No real bank, payment gateway, or live currency service is contacted.
- PDF export uses the browser's print dialog; choose **Save as PDF**.
