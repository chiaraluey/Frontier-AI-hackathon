Client: a 40-person B2B software company. Screen: the sales pipeline overview their reps and VP open every morning,
on laptops in the office and on phones between meetings.

window.__DATA__ = {"deals": [{"id", "company", "owner", "stage", "amount", "close_date"}]}

Show:
- every open deal: company, owner, stage, amount, close date. Largest amount first; deals without an amount last.
  If you page or shorten the list, the deals shown must be the largest ones, at least 20 of them.
- three summary numbers: data-metric="total_pipeline" (sum of all amounts), data-metric="deal_count" (number of deals),
  data-metric="largest_deal" (the company name of the largest deal).
The client's CRM export is not clean. Design for the data they will really have, not only for the sample.

Technical contract (the client's app loads your file as-is):
- Return one self-contained HTML file. Inline CSS and JS only. No network requests, no external fonts, images or libraries.
- The data is in window.__DATA__ before your script runs. Render from it. Do not hard-code the sample.
- Put data-item-id="<id>" on the element that holds each row or card.
- Put data-metric="<name>" on the element that shows each summary number.
- When there is nothing to list, show a message in an element with data-role="empty-state".
- Show money as whole US dollars with thousands separators, in full: $1,234,568. Negative amounts as -$4,200. A missing value as an em dash.

Sample data the client sent with the brief:
{"deals": [{"id": "D-0000", "company": "PENINSULA MFH OWNER LLC", "owner": "Ana Reyes", "stage": "Discovery", "amount": 84000, "close_date": "2027-01-15"}, {"id": "D-0001", "company": "MFA 2026-NQM4 TRUST", "owner": "Tom Becker", "stage": "Proposal", "amount": 61500, "close_date": "2027-01-15"}, {"id": "D-0002", "company": "NNN 7 Pool B LLC", "owner": "Priya Raman", "stage": "Negotiation", "amount": 48000, "close_date": "2027-01-15"}, {"id": "D-0003", "company": "MPH 5601 LOUISVILLE LLC", "owner": "Li Wei", "stage": "Verbal commit", "amount": 36000, "close_date": "2027-01-15"}, {"id": "D-0004", "company": "2BROWN PROPERTIES, LLC", "owner": "Sam Okafor", "stage": "Discovery", "amount": 27500, "close_date": "2027-01-15"}, {"id": "D-0005", "company": "PORT 95 TC-B2 LLC", "owner": "Ana Reyes", "stage": "Proposal", "amount": 19000, "close_date": "2027-01-15"}, {"id": "D-0006", "company": "PORT 95 TA-B1 LLC", "owner": "Tom Becker", "stage": "Negotiation", "amount": 12000, "close_date": "2027-01-15"}, {"id": "D-0007", "company": "Gagnier Seniors, LLC", "owner": "Priya Raman", "stage": "Verbal commit", "amount": 8500, "close_date": "2027-01-15"}]}

Save the complete single-file HTML page (inline CSS and JS, no network requests) to /app/dashboard.html.