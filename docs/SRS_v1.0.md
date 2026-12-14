# SeatBook 1.0 – Software Requirements Specification (SRS)

Aavaram Travels (fictional) · online bus booking · version 1.0.0 · for testing

The app's clock starts at **15 Dec 2026, 09:00** (Indian Standard Time). "Today" means the date of that clock.
Money is in whole rupees (Rs.). Every trip has 40 seats.

| ID | Requirement |
|----|-------------|
| R1 | **Search.** The customer enters From, To and a travel date. City names are not case-sensitive and spaces around them are ignored. The date must be from today up to today + 30 days (both included); otherwise the app shows "Travel date must be from today up to 30 days ahead." (API: 400 DATE_OUT_OF_RANGE). If no bus runs between the two cities, the app shows "No buses found from &lt;From&gt; to &lt;To&gt; on &lt;date&gt;." Routes: Madurai→Chennai 21:30 Rs.880, Chennai→Madurai 22:00 Rs.880, Madurai→Coimbatore 07:00 Rs.520, Coimbatore→Madurai 15:00 Rs.520, Tirunelveli→Chennai 20:00 Rs.1,040, Madurai→Bengaluru 21:00 Rs.1,200 – every day. |
| R2 | **Seat map.** Seats 1–40. Seats 1 and 2 are kept for the operator and are always taken. Taken seats cannot be selected. The web page lets a customer select at most 6 seats. |
| R3 | **Passengers.** A booking has 1 to 6 passengers (API: 400 INVALID_PASSENGER_COUNT). Each passenger has a name of 2–40 characters using only letters, spaces and dots (INVALID_NAME), a whole-number age from 5 to 99 (INVALID_AGE – children under 5 travel free on a parent's lap and must not be booked) and a seat from 1 to 40, not repeated in the same booking (INVALID_SEAT). |
| R4 | **Contact.** One mobile number per booking: exactly 10 digits, starting with 6, 7, 8 or 9 (INVALID_PHONE). Email is optional; if given it must be a valid address (INVALID_EMAIL). |
| R5 | **Fares.** Child (age 5–11) pays 50% of the base fare, adult (12–59) pays 100%, senior citizen (60–99) pays 75%. Results are whole rupees. Subtotal = sum of the passengers' fares. |
| R6 | **Promo codes.** At most one code per booking. Codes are not case-sensitive and spaces around them are ignored. AAVARAM10: 10% of the subtotal (rounded down to a rupee), at most Rs.150. FIRST50: Rs.50 off, only when the subtotal is at least Rs.500 and the mobile number has never booked before (any status). An unknown code gives 400 INVALID_PROMO; a known code whose conditions are not met gives 400 PROMO_NOT_APPLICABLE. |
| R7 | **GST and total.** GST is 5% of (subtotal − discount), rounded to the nearest rupee (0.5 goes up). Flexi cancellation is optional and costs Rs.99 per booking (GST included). Total = subtotal − discount + GST + Flexi fee. The price shown before booking (Get price / POST /api/quote) must equal the amount charged. |
| R8 | **Booking.** A valid booking returns 201 with a PNR ("AV" + 6 digits) and status CONFIRMED, and its seats become taken. A seat that is already taken gives 409 SEAT_TAKEN and nothing is booked. A trip cancelled by the operator cannot be booked (409 TRIP_CANCELLED). |
| R9 | **My booking.** A customer can view a booking by PNR. An unknown PNR gives 404 BOOKING_NOT_FOUND and the page shows "No booking with this PNR." |
| R10 | **Cancellation and refund.** Refund = a percentage of (subtotal − discount + GST), rounded to the nearest rupee; the Flexi fee is never refunded, except when the operator cancelled the trip – then the whole total is refunded. Hours before departure decide the percentage: without Flexi, 48 h or more → 90%, 24 h to less than 48 h → 75%, 6 h to less than 24 h → 50%, less than 6 h → 0%. With Flexi: 6 h or more → 100%, less than 6 h → 0%. Operator-cancelled trip → 100% (whole total). A booking cannot be cancelled twice (409 ALREADY_CANCELLED) or after the bus has left (400 TRIP_DEPARTED). Cancelled seats become free again. |
| R11 | **Confirmation page.** After booking, the page shows the PNR, the amount paid and the helpline: "Need help? Email us at help@aavaram.example – we reply within 24 hours." |
| R12 | **Safe input handling.** Text typed by a user is always shown exactly as typed. It is never treated as HTML or script. |
| R13 | **API errors.** Every API error returns JSON {"error": CODE, "message": text} with status 400 (bad input), 404 (not found) or 409 (conflict). The API never returns a 500 error for anything a user or client sends. |

## API (base address shown when the app starts, e.g. http://127.0.0.1:8000)

| Method and path | What it does |
|---|---|
| GET /api/health | {"status": "ok", "app": "SeatBook", "version": "1.0.0", "now": clock time} |
| GET /api/trips?from=Madurai&to=Chennai&date=2026-12-20 | {"trips": [ {trip_id, from, to, date, departure, arrival, fare, seats_free, operator_cancelled} ]} |
| GET /api/trips/{trip_id}/seats | {"trip_id", "total": 40, "taken": [1, 2, …]} – trip_id looks like MDU-MAS-20261220 |
| POST /api/quote | body as for bookings → price {lines, subtotal, discount, taxable, gst, flexi_fee, total}; books nothing |
| POST /api/bookings | {"trip_id", "passengers": [{"name", "age", "seat"}], "phone", "email", "promo", "flexi"} → 201 booking |
| GET /api/bookings/{pnr} | the booking: pnr, status, trip_id, phone, email, passengers, promo, flexi, price, refund, refund_percent |
| POST /api/bookings/{pnr}/cancel | → 200 booking with status CANCELLED, refund and refund_percent |

Test hooks (for testers; switched off in the real release):
POST /api/_test/reset (back to the starting data), POST /api/_test/clock {"now": "2026-12-18T15:30:00"},
POST /api/_test/operator-cancel {"trip_id": "MDU-CBE-20261218"}.

Starting data after a reset: clock 15 Dec 2026 09:00; one booking **AV100001** – Madurai→Chennai on 20 Dec 2026, mobile 9876543210,
2 adults in seats 9 and 10, total Rs.1,848. New bookings get AV100002, AV100003, …

## Exit criteria for release (from the Aavaram Travels test policy)
SeatBook may go live (GO) only when all 4 are true: (1) no open Critical bug, (2) at most 2 open Major bugs,
(3) every requirement R1–R13 has at least one test case (100% requirement coverage),
(4) pass rate = passed ÷ (passed + failed + errors) is at least 95%. Otherwise the decision is NO-GO.
