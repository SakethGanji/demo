Generic screen kind: list / new entry / settings (25 of the 27 screens)
[noticed]
Applies to every module screen except payments/domestic and payments/approvals (international and standing-orders are generic too).
List /<module>/<screen>: heading "<Module>: <Screen>"; GET filter form "Status" (select name=status: All, Open, Closed, Pending; button "Apply filter"; URL ?status=Open); text "12 rows"; table ID / Name / Status with 12 placeholder rows "Item 1001".."Item 1012" (status cycles Closed, Pending, Open). Same data on every screen, so the data tells you nothing about the screen. Table header row is inside tbody (counting tbody tr gives 13). Links: "New entry", "Settings".
New /<module>/<screen>/new: "New entry in <Screen>"; POST form: Name (text), Send notifications (checkbox), Save.
Settings /<module>/<screen>/settings: "<Screen> settings"; identical form (Name, Send notifications, Save). Exception: /admin/settings/ is a list screen, its own settings page is /admin/settings/settings.
Checker sees the same as maker on all of these. Save was not pressed (would create/change data).
Update after release (t3): New entry on a generic screen (tested accounts/savings/new) says 'Saved.' but the list stays at 12 rows and the new name does not appear (unconfirmed whether the list is meant to show new entries; test data is static placeholder). No console errors on any page apart from the expected 404s.
