# HTML/Tailwind visual verification

Actual Chrome inspection on 2 December 2026 using a temporary localhost preview.
The preview used a disposable SQLite database and temporary synthetic admin account;
no active account or password was added to the actual project database.

## Desktop observations
- Login rendered with split dark branding panel and labelled username/password form.
- Sign-in navigated to dashboard with sidebar, UTC label, four status cards and upcoming appointment table.
- Patient directory displayed three seeded patients with contact details and edit/delete links.
- Booking form displayed patient/professional/service choices, datetime input and action buttons.
- Local compiled stylesheet loaded; no script or remote stylesheet was required.

## Mobile observations (390x844 viewport override)
- Navigation wrapped, account/sign-out row compacted and cards stacked in one column.
- Patient input fields, date picker and save/cancel buttons fit the viewport.
- An initially observed page-wide horizontal scrollbar came from a visually hidden
  table header. Giving table headers a relative positioning context fixed it.
- Final measured root clientWidth=375 and scrollWidth=375 (scrollbar included in
  the 390px viewport). The table alone had content=731 and visible=333, confirming
  horizontal scrolling stays inside its container rather than widening the page.
- Viewport override reset, preview tabs closed and temporary preview server stopped.

The final footer's encoding artifact was corrected in the UTF-8 template source.
These are actual observations; no screenshots were saved as separate image files.
