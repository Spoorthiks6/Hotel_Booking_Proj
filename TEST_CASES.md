# Hotel Booking Platform - Test Cases

## TC-01 - Select today's date
- Area: Search
- Test: Select today's date as the check-in date
- Expected: Today's date should be selectable
- Result: Pass / Fail

## TC-02 - Past check-in date
- Area: Search
- Test: Try selecting a date before today
- Expected: Past dates should not be selectable
- Result: Pass / Fail

## TC-03 - Past check-out date
- Area: Search
- Test: Try selecting a check-out date before today
- Expected: Past dates should not be selectable
- Result: Pass / Fail

## TC-04 - Same check-in and check-out date
- Area: Search
- Test: Select 20 Sep as both check-in and check-out
- Expected: System should not allow the same date for both
- Result: Pass / Fail

## TC-05 - Check-out after check-in
- Area: Search
- Test: Select 20 Sep as check-in and 22 Sep as check-out
- Expected: Dates should be accepted
- Result: Pass / Fail

## TC-06 - Search dates carried to hotel page
- Area: Date selection
- Test: Search for 20-22 Sep and open a hotel
- Expected: The same dates should be shown on the hotel page
- Result: Pass / Fail

## TC-07 - Change dates on hotel page
- Area: Date selection
- Test: Change the selected dates on the hotel page
- Expected: Room availability and price should update
- Result: Pass / Fail

## TC-08 - Booking confirmation
- Area: Booking
- Test: Click "Book this room"
- Expected: Booking confirmation should be shown before booking
- Result: Pass / Fail

## TC-09 - Cancel booking confirmation
- Area: Booking
- Test: Click "Cancel booking" from My Bookings
- Expected: A confirmation message should appear
- Result: Pass / Fail

## TC-10 - Confirm booking
- Area: Booking
- Test: Confirm a booking with valid dates
- Expected: Booking should be created successfully
- Result: Pass / Fail

## TC-11 - Past date through API
- Area: Booking
- Test: Send a booking request with a past date
- Expected: Backend should reject the booking
- Result: Pass / Fail

## TC-12 - Double booking
- Area: Booking
- Test: Book Room 101 for 1-5 Oct and try booking it again for 3-6 Oct
- Expected: Overlapping booking should not be allowed
- Result: Pass / Fail

## TC-13 - Room available after cancellation
- Area: Booking
- Test: Cancel an existing booking
- Expected: The room should become available for those dates
- Result: Pass / Fail

## TC-14 - Staff sees own hotel
- Area: Staff access
- Test: Login using the Grand Palace staff account
- Expected: Staff should see and manage their own hotel
- Result: Pass / Fail

## TC-15 - Staff cannot access another hotel's bookings
- Area: Staff access
- Test: Try to get another hotel's booking data using Grand Palace staff account
- Expected: Access should be blocked
- Result: Pass / Fail

## TC-16 - Staff cannot access another hotel's dashboard
- Area: Staff access
- Test: Try to open another hotel's revenue, occupancy, trends or cancellation data
- Expected: Access should be blocked
- Result: Pass / Fail

## TC-17 - Create hotel profile
- Area: Hotel profile
- Test: Login as staff without a hotel and enter valid hotel details
- Expected: Hotel profile should be created
- Result: Pass / Fail

## TC-18 - Edit own hotel profile
- Area: Hotel profile
- Test: Change hotel name, address, amenities or description
- Expected: Changes should be saved
- Result: Pass / Fail

## TC-19 - Edit another hotel
- Area: Hotel profile
- Test: Try to edit another hotel's profile
- Expected: Update should not be allowed
- Result: Pass / Fail

## TC-20 - Add room
- Area: Rooms
- Test: Add a room with room number, type, price and capacity
- Expected: Room should be added successfully
- Result: Pass / Fail

## TC-21 - Duplicate room number
- Area: Rooms
- Test: Add the same room number twice in one hotel
- Expected: Duplicate room number should not be allowed
- Result: Pass / Fail

## TC-22 - Change room price
- Area: Rooms
- Test: Change the base price of a room
- Expected: New price should be saved
- Result: Pass / Fail

## TC-23 - Block room
- Area: Rooms
- Test: Block a room and select the maintenance state
- Expected: Room should become unavailable
- Result: Pass / Fail

## TC-24 - Unblock room
- Area: Rooms
- Test: Unblock a previously blocked room
- Expected: Room should become available again
- Result: Pass / Fail

## TC-25 - Hotel-wide price override
- Area: Price override
- Test: Add a +20% price override for all rooms for a future festival period
- Expected: Override should apply to all rooms during that period
- Result: Pass / Fail

## TC-26 - Room-specific price override
- Area: Price override
- Test: Add a +₹500/night override for Room 101 for a future date range
- Expected: Override should apply only to Room 101
- Result: Pass / Fail

## TC-27 - Dynamic and manual pricing
- Area: Price override
- Test: Add a manual override during a high-occupancy period
- Expected: Final room price should include the applicable pricing rules
- Result: Pass / Fail

## TC-28 - Past price override
- Area: Price override
- Test: Try creating an override starting before today
- Expected: Past date override should not be accepted
- Result: Pass / Fail

## TC-29 - Room date calendar
- Area: Calendar
- Test: Open the Staff Dashboard and select a date range
- Expected: Room availability should be shown for each date
- Result: Pass / Fail

## TC-30 - Booking shown in calendar
- Area: Calendar
- Test: Book a room and refresh the calendar
- Expected: The booking should appear on the selected dates
- Result: Pass / Fail

## TC-31 - Blocked room shown in calendar
- Area: Calendar
- Test: Block a room and refresh the calendar
- Expected: The room should show as blocked
- Result: Pass / Fail

## TC-32 - Revenue dashboard
- Area: Revenue
- Test: Open Revenue Dashboard and select a date range
- Expected: Revenue details should be shown for that range
- Result: Pass / Fail

## TC-32A - Revenue based on stay dates
- Area: Revenue
- Test: Make a booking on 19 Sep for a stay from 25-28 Sep and check the 25-28 Sep range
- Expected: Revenue should be counted under the stay dates
- Result: Pass / Fail

## TC-32B - Older booking price
- Area: Revenue
- Test: Check a booking created before the pricing update
- Expected: Revenue should still be calculated correctly
- Result: Pass / Fail

## TC-33 - Occupancy dashboard
- Area: Occupancy
- Test: Open Occupancy Dashboard and select a date range
- Expected: Occupancy details should be shown
- Result: Pass / Fail

## TC-34 - Booking trends
- Area: Booking Trends
- Test: Open Booking Trends and select a date range
- Expected: Booking trend data should be displayed
- Result: Pass / Fail

## TC-35 - Cancellation analysis
- Area: Cancellation Analysis
- Test: Open Cancellation Analysis and select a date range
- Expected: Cancellation details should be displayed
- Result: Pass / Fail

## TC-35A - Cancellation on end date
- Area: Cancellation Analysis
- Test: Cancel a booking on the selected To date
- Expected: The cancellation should be included in the results
- Result: Pass / Fail

## TC-35B - Cancellation date vs booking date
- Area: Cancellation Analysis
- Test: Cancel a booking created earlier while the selected range contains the cancellation date
- Expected: It should be counted based on the cancellation date
- Result: Pass / Fail

## TC-38A - Staff My Bookings hidden
- Area: Staff navigation
- Test: Login as staff
- Expected: Staff should not see the customer My Bookings section
- Result: Pass / Fail

## TC-36 - Staff dashboard data isolation
- Area: Dashboard
- Test: Create bookings in two hotels and check both staff accounts
- Expected: Each staff account should only see its own hotel's data
- Result: Pass / Fail

## TC-37 - Customer cannot open staff dashboard
- Area: Authentication
- Test: Login as customer and open `/staff`
- Expected: Customer should not get access
- Result: Pass / Fail

## TC-38 - Staff can open staff dashboard
- Area: Authentication
- Test: Login as staff and open `/staff`
- Expected: Staff dashboard should open
- Result: Pass / Fail

## TC-39 - Seed data
- Area: Database
- Test: Run `npm run seed`
- Expected: Seed data should be added successfully
- Result: Pass / Fail

## TC-40 - API health check
- Area: API
- Test: Open `GET /api/health`
- Expected: API should return a successful health response
- Result: Pass / Fail

## TC-41 - Change hotel page dates
- Area: Hotel detail
- Test: Open a hotel with selected dates and change either date
- Expected: New dates should be accepted and availability should update
- Result: Pass / Fail

## TC-42 - Select dates directly on hotel page
- Area: Hotel detail
- Test: Open a hotel without search dates and select check-in and check-out
- Expected: Dates should be selectable before booking
- Result: Pass / Fail

## TC-43 - Availability updates after date selection
- Area: Availability
- Test: Select valid dates on the hotel page
- Expected: Each room should immediately show Available or Not available
- Result: Pass / Fail

## TC-44 - Review star selection
- Area: My Bookings
- Test: Click between 1 and 5 stars
- Expected: The selected number of stars should be highlighted
- Result: Pass / Fail

## TC-45 - Future analytics dates
- Area: Staff analytics
- Test: Select a future date range in any analytics dashboard
- Expected: The selected future range should be accepted
- Result: Pass / Fail

## TC-46 - Analytics end date
- Area: Staff analytics
- Test: Select a range ending today
- Expected: Data/events on the end date should be included
- Result: Pass / Fail

## TC-47 - Upload hotel photos
- Area: Staff hotel profile
- Test: Upload one or more hotel images and save
- Expected: Images should be saved with the hotel
- Result: Pass / Fail

## TC-48 - View hotel photos as customer
- Area: Customer hotel detail
- Test: Open the updated hotel as a customer
- Expected: Uploaded hotel images should appear in the gallery
- Result: Pass / Fail

## TC-49 - Upload room photos
- Area: Staff room management
- Test: Add or edit a room and upload room images
- Expected: Room images should be saved
- Result: Pass / Fail

## TC-50 - View room photo gallery
- Area: Customer hotel detail
- Test: Open a room and click through its photos
- Expected: Room photos should change correctly
- Result: Pass / Fail
