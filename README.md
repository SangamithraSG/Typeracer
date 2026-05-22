***

# TypeRacer Tournament – Multiplayer Typing Game

A real‑time multiplayer typing speed game built in Python using `socket` and `tkinter`. Players connect to a central server, log in, and compete in a two‑round tournament where slowest typers are eliminated, and the last remaining winner is crowned.

This project includes:
- A **TypeRacerClient** (GUI via `tkinter`) for each player.
- A **TypeRacerServer** that coordinates the game, manages rounds, calculates scores, and broadcasts game state.
- Persistence of typing scores to `scores.txt`.
- In‑game leaderboard and round‑by‑round results.

***

## 📦 Project Structure

```
.
├── server.py                # Main server logic
├── client.py                # Main client GUI (your code above)
├── texts/                   # Text files for each difficulty
│   ├── easy.txt
│   ├── medium.txt
│   └── hard.txt
└── scores.txt               # Persistent scores storage (auto‑created)
```

***

## 🏁 How the Game Works

1. **Server Startup**  
   - Starts a TCP server on `0.0.0.0:9999`.  
   - Waits for at least **3 players** to connect before the tournament starts.  
   - Manages game state: `waiting`, `countdown`, `typing`, and `results`.

2. **Player Login**  
   - Each player launches `client.py` and enters a username.  
   - The client connects to the server; usernames must be unique.  
   - Once the server has 3+ players, it starts **Round 1**.

3. **Tournament Rounds**  
   - **Round 1 (3+ players)**  
     - Players see a countdown and then a text to type.  
     - After everyone submits, the **slowest typist is eliminated**.  
   - **Round 2 (≥2 players)**  
     - Remaining players race again.  
     - The **fastest typist is declared winner**, then the game ends.

4. **Results & Leaderboard**  
   - After each round, the client shows:
     - Per‑player WPM, accuracy, and time taken.  
     - The eliminated player (Round 1 only).  
     - Global leaderboard built from all saved scores.  
   - The server saves every score to `scores.txt` so the leaderboard improves over time.

***

## 📊 Core Metrics

- **WPM (Words Per Minute)**  
  \[
  \text{WPM} = \left(\frac{\text{number of words typed}}{\text{time taken in seconds}}\right) \times 60
  \]

- **Accuracy**  
  \[
  \text{Accuracy} = \left(\frac{\text{correct characters}}{\text{total characters in target text}}\right) \times 100
  \]

The server tracks:
- `wpm`
- `accuracy`
- `time_taken`
- `difficulty` (easy / medium / hard)

***

## 🧩 Server (`server.py`)

### 1. Network & Communication

- Uses **TCP sockets** (`socket.AF_INET`, `SOCK_STREAM`).  
- Messages are sent with a **4‑byte length prefix** (using `struct.pack('!I', length)`), then the JSON payload.  
  - This avoids message fragmentation and holds the full message length.  
- The server:
  - `bind`s to `0.0.0.0:9999` and `listen` for connections.  
  - Runs a daemon thread per client (`handle_client`).  
  - Maintains `self.clients` (username → socket) and `self.scores` (username → {wpm, accuracy, time_taken}).

### 2. Game State & Tournament Flow

- **States**  
  - `waiting`: Collecting players (≥3 needed).  
  - `countdown`: 5‑second countdown text broadcast.  
  - `typing`: Players type and submit.  
  - `results`: Show round results and update leaderboard.

- **Round Logic**  
  - `start_tournament()` → `start_round()`  
  - `start_round()`:
    - Clears `self.scores`.  
    - Chooses difficulty:  
      - Round 1 → `easy`  
      - Round 2 → `medium`  
    - Picks a random text from `texts[easy/medium]`.  
    - Broadcasts countdown, then starts `countdown_timer()` in a thread.

- **Countdown Timer**  
  - Counts from 5 down to 0, broadcasting `countdown_update` every second.  
  - Then switches to `typing` state and broadcasts `start_typing` with `start_time = time.time()`.

- **Receiving Typing**  
  - On `action: 'typing'`:
    - Compute WPM and accuracy from `typed_text` vs `self.current_text`.  
    - Save to `self.scores[username]` and to `scores.txt`.  
  - When **all players** submit:
    - `end_round()` is called.

### 3. Elimination & Game End

- **Round 1**  
  - Find the player with the **lowest WPM** and eliminate them.  
  - Remove from `self.clients` and close their socket.  
  - Increment `self.current_round` and start **Round 2**.

- **Round 2**  
  - Winner is the player with the **highest WPM**.  
  - Broadcast `game_over` and close all sockets.  
  - Set `game_state = 'waiting'` for future tournaments.

### 4. Scores & Leaderboard

- `save_score(...)`  
  - Writes each score to `scores.txt` in format:  
    `username|wpm|accuracy|difficulty|timestamp`

- `get_leaderboard()`  
  - Reads `scores.txt`.  
  - For each user:
    - Keeps their **highest WPM**.  
    - Averages their **accuracy** across all attempts.  
  - Returns up to **top 5 players** sorted by WPM descending.

***

## 🖥️ Client (`client.py` / `TypeRacerClient`)

### 1. GUI with `tkinter`

- Startup window:
  - Login frame with:
    - Username entry.
    - “Join Game” button (`login`).
- After login:
  - Game frame containing:
    - Round number and difficulty.
    - Countdown label.
    - Text to type (`text_display`).
    - Typing entry box (`typing_entry`).
    - Round results (WPM, accuracy, eliminated).
    - Leaderboard (top 5 overall).

### 2. Client–Server Protocol

- Messages are JSON objects serialized with `json.dumps` and sent with a 4‑byte length header, just like the server.  
- Key actions:
  - `action: 'login'`  
    - Sent when user clicks “Join Game”.  
    - Server replies with `status: 'success'` or `'failed'`.
  - `action: 'typing'`  
    - Sent when user presses Enter after typing.  
    - Includes `typed_text` and `start_time`.

- On receiving messages in `receive_messages()`:
  - `login` → show game frame or error.  
  - `countdown`, `countdown_update`, `start_typing` → update labels and enable typing box.  
  - `results` → populate round‑results text and update leaderboard.  
  - `game_over` → show winner and disable typing.

### 3. Threading & UI Thread Safety

- Separate background thread for `receive_messages`.  
- All GUI updates use `self.root.after(0, ...)` to safely schedule on the main Tk thread.

### 4. Cleanup

- `on_closing()` closes the socket and destroys the root window.

***

## 📂 Text Files (`texts/`)

- Structure:
  - `texts/easy.txt`  
  - `texts/medium.txt`  
  - `texts/hard.txt`  

Each file contains multiple lines of text, one per available prompt.  
If a file is missing, the server falls back to a simple “Sample easy/medium/hard text” line.

***

## 📝 Running the Project

### 1. Server Setup

1. Create the texts directory and files:
   ```bash
   mkdir texts
   echo "Quick brown fox jumps over the lazy dog." > texts/easy.txt
   echo "Learning to type faster improves your productivity and coding speed." > texts/medium.txt
   echo "The intricate web of machine learning algorithms builds complex models from simple data patterns." > texts/hard.txt
   ```

2. Start the server:
   ```bash
   python3 server.py
   ```

3. The server prints:
   ```
   Server started on port 9999...
   New connection from 127.0.0.1:...
   {username} logged in. Current players: 3
   ```

### 2. Client Setup

1. Open multiple terminals and run:
   ```bash
   python3 client.py
   ```

2. In each client:
   - Enter a unique player name.
   - Click “Join Game”.

3. Once **3+ players** are connected:
   - Tournament starts automatically.
   - You’ll see countdown, then a text to type.
   - Type it and press Enter to submit.

***

## 🧪 Example Gameplay Flow

1. **Server**:
   - Round 1, `easy`, text: `"Quick brown fox jumps over the lazy dog."`.  
   - Countdown 5, 4, 3, 2, 1 → “Go!”.

2. **Players**:
   - Type the text and submit.
   - Server computes WPM and accuracy for each.

3. **End Round 1**:
   - Identifies the slowest player by WPM and eliminates them.
   - Shows round results and leaderboard.

4. **Round 2**:
   - Remaining players compete again (on `medium` text).
   - After submissions, the fastest wins and the game ends.

***

## 📋 Features Summary

| Feature                           | Description                                                                 |
|-----------------------------------|-----------------------------------------------------------------------------|
| Multiplayer TCP lobby             | ≥3 players required to start; usernames must be unique.                    |
| Two‑round tournament              | Eliminate slowest in Round 1; crown winner in Round 2.                     |
| Real‑time state updates           | Countdown, text, and “Go!” broadcasted to all clients.                     |
| WPM & accuracy calculation        | Based on typed vs target text and time taken.                              |
| Persistent scores                 | Every submission saved to `scores.txt`.                                    |
| Leaderboard                       | Top‑5 players across all sessions, ranked by best WPM.                     |
| Robust messaging protocol         | Length‑prefixed JSON messages to avoid fragmentation.                      |
| Thread‑safe GUI                   | Background socket thread uses `root.after(...)` for Tk updates.            |
| Clean exit & error handling       | Graceful disconnection on client close or server crash.                    |

***

## 🛠️ Future Improvements

- Add more rounds or configurable tournament length.  
- Implement difficulty scaling (e.g., word length, language complexity).  
- Add a “replay” or “practice” mode (single‑player only).  
- Persist leaderboard across server restarts more cleanly (e.g., JSON instead of text).  
- Add color‑coded UI feedback (e.g., green/red for accuracy).  
- Host the server on a public IP or cloud for remote multiplayer.

