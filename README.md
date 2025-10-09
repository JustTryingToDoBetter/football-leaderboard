# Football Leaderboard

This project is a minimal backend and static frontend for tracking
high scores in a football (soccer) context.  Unlike the more
ambitious `Real‑Time Leaderboard Service` described in earlier
iterations of this repository, this implementation does **not**
require user registration or authentication.  Instead, anyone can
submit scores for named teams and watch the leaderboard update live.

## Features

* **Submit Scores:** Send a POST request with a team name and score.  If
  the score is higher than the team’s current record it will be
  recorded, otherwise it will be ignored.  Lower scores never
  overwrite a higher score.
* **View Leaderboard:** A simple REST endpoint returns the top N
  entries ordered by score.  Clients can specify how many entries
  they wish to retrieve (default is 10).
* **Real‑Time Updates:** A WebSocket endpoint broadcasts updates
  whenever a team improves their score.  The provided static page
  subscribes to these events and refreshes its view automatically.
* **Static Frontend:** The `static/index.html` file serves as a
  placeholder UI.  It fetches the current leaderboard and listens for
  updates via WebSocket.  Styling is intentionally simple so you can
  customise it later.

## Quick Start

1. Install Python 3.11+ and optionally create a virtual environment.
2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Start the development server:

   ```bash
   uvicorn football_leaderboard.backend.main:app --reload
   ```

   By default the API will listen on `http://127.0.0.1:8000`.

4. Open your browser at `http://127.0.0.1:8000/index.html` to view the
   live leaderboard.

## API Overview

### Submit a Score

```
POST /score?team=<TeamName>&score=<Number>
```

Example:

```bash
curl -X POST "http://127.0.0.1:8000/score?team=Ajax&score=42"
```

If the submitted `score` is higher than any existing score for that
team, the entry will be updated and a message will be broadcast to
connected WebSocket clients.

### Get Leaderboard

```
GET /leaderboard?limit=10
```

Returns a JSON array of objects in the form `{ "team": "...", "score": N }` sorted
in descending order by score.  The `limit` parameter controls how many
entries are returned (default `10`, maximum `100`).

### WebSocket Updates

Clients can subscribe to real‑time updates by opening a WebSocket
connection to `/ws`.  Whenever a higher score is submitted the server
will send a JSON message containing the updated `team` and `score`.
The static frontend reconnects automatically if the connection drops.

## Development Notes

This implementation stores leaderboard data in memory.  If you want
scores to persist across restarts or share state between multiple
instances, consider integrating a backing store such as Redis or a
database.  Similarly, you may want to secure write access by adding
authentication or rate limiting before deploying publicly.

Feel free to customise the `static/index.html` file to suit your
design preferences.  The page intentionally uses basic HTML, CSS
and vanilla JavaScript so it can run as a **static** site without
build tooling.  For a richer user experience you could integrate
frameworks like React or Vue, but this is beyond the scope of the
current implementation.