# Mission

I want to create an application that simulates the movement of trains between different stations (cities) in Australia. I also want to simulate travellers going from station to station with origins and destinations located around these stations. I want to visualise all of this movement in a frontend web app

# Technology choices

I want this application to use the following tech stack

- Frontend using react
- Backend storage using valkey (do not use redis)
- Backend api using fast api
- Simulate trains and travellers in seperate processes using python
- Helper scripts (like loading data) should use python as well

# Logic

- Trains and travellers should update their valkey entries every second with their new gps coordinates
- Travellers first spawn near a train station and move towards it
- When travellers first spawn they should decide what route they want to take to get from one station to another. It is possible that they may have to travel along multiple routes to reach their destination.
- Once a traveller has reached a train station they should subscribe to all train arrivals at that station
- When a train arrives at a train station all of the travellers subscribe to that station should be notified
- A traveller decides if they want to get on the train when it gets to their station
- A traveller then subscribes to the train to know when it arrives at the station they want to get off at
- If a train arrives at a station the traveller can decide if they want to get off the train and go to the station
- When a traveller gets off a train they will either go to their destination near the station or wait for another train to take them further along their journey
