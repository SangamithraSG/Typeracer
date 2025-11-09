import socket
import threading
import json
import time
import random
import struct
from datetime import datetime

# Initialize text file for scores
def init_scores_file():
    try:
        # Create or ensure scores.txt exists
        with open('scores.txt', 'a') as f:
            pass
    except Exception as e:
        print(f"Error initializing scores file: {e}")

# Load texts
def load_texts():
    texts = {'easy': [], 'medium': [], 'hard': []}
    for level in texts:
        try:
            with open(f'texts/{level}.txt', 'r') as f:
                texts[level] = [line.strip() for line in f if line.strip()]
        except FileNotFoundError:
            texts[level] = [f"Sample {level} text"]  # Fallback text
    return texts

# Server class
class TypeRacerServer:
    def __init__(self):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(('0.0.0.0', 9999))
        self.server.listen(5)
        self.clients = {}  # {username: socket}
        self.scores = {}  # {username: {wpm, accuracy, time_taken}}
        self.texts = load_texts()
        self.game_state = 'waiting'  # waiting, countdown, typing, results
        self.current_round = 0
        self.current_text = ''
        self.difficulty = 'easy'
        init_scores_file()
        print("Server started on port 9999...")

    def send_message(self, client_socket, message):
        try:
            # Encode JSON message
            msg = json.dumps(message).encode('utf-8')
            # Prepend 4-byte length
            length = len(msg)
            client_socket.send(struct.pack('!I', length))
            client_socket.send(msg)
        except:
            pass

    def broadcast(self, message):
        for client_socket in list(self.clients.values()):
            self.send_message(client_socket, message)

    def receive_message(self, client_socket):
        try:
            # Read 4-byte length
            length_data = client_socket.recv(4)
            if not length_data:
                return None
            length = struct.unpack('!I', length_data)[0]
            # Read message
            data = b""
            while len(data) < length:
                packet = client_socket.recv(length - len(data))
                if not packet:
                    return None
                data += packet
            return json.loads(data.decode('utf-8'))
        except:
            return None

    def handle_client(self, client_socket):
        username = None
        try:
            while True:
                packet = self.receive_message(client_socket)
                if not packet:
                    break
                action = packet.get('action')

                if action == 'login':
                    username = packet['username']
                    if username in self.clients:
                        self.send_message(client_socket, {'action': 'login', 'status': 'failed', 'message': 'Username already taken'})
                        continue
                    self.clients[username] = client_socket
                    self.send_message(client_socket, {'action': 'login', 'status': 'success'})
                    print(f"{username} logged in. Current players: {len(self.clients)}")
                    if len(self.clients) >= 3 and self.game_state == 'waiting':
                        self.start_tournament()

                elif action == 'typing':
                    if username in self.clients and self.game_state == 'typing':
                        typed_text = packet['typed_text']
                        end_time = time.time()
                        start_time = packet['start_time']
                        time_taken = end_time - start_time
                        correct_chars = sum(1 for a, b in zip(typed_text, self.current_text) if a == b)
                        accuracy = (correct_chars / len(self.current_text)) * 100 if self.current_text else 0
                        wpm = (len(typed_text.split()) / time_taken) * 60 if time_taken > 0 else 0
                        self.scores[username] = {'wpm': wpm, 'accuracy': accuracy, 'time_taken': time_taken}
                        self.save_score(username, wpm, accuracy, self.difficulty)
                        if len(self.scores) == len(self.clients):
                            self.end_round()

        except Exception as e:
            print(f"Error with client {username}: {e}")
        finally:
            if username in self.clients:
                del self.clients[username]
            try:
                client_socket.close()
            except:
                pass
            print(f"Client {username} disconnected. Current players: {len(self.clients)}")

    def save_score(self, username, wpm, accuracy, difficulty):
        try:
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            with open('scores.txt', 'a') as f:
                f.write(f"{username}|{wpm}|{accuracy}|{difficulty}|{timestamp}\n")
        except Exception as e:
            print(f"Error saving score: {e}")

    def get_leaderboard(self):
        leaderboard = {}
        try:
            with open('scores.txt', 'r') as f:
                for line in f:
                    if not line.strip():
                        continue
                    username, wpm, accuracy, _, _ = line.strip().split('|')
                    wpm = float(wpm)
                    accuracy = float(accuracy)
                    if username not in leaderboard:
                        leaderboard[username] = {'wpm': wpm, 'accuracy': [accuracy]}
                    else:
                        leaderboard[username]['wpm'] = max(leaderboard[username]['wpm'], wpm)
                        leaderboard[username]['accuracy'].append(accuracy)
            # Format leaderboard
            result = [
                {'username': username, 'wpm': data['wpm'], 'accuracy': sum(data['accuracy']) / len(data['accuracy'])}
                for username, data in leaderboard.items()
            ]
            # Sort by WPM descending and limit to top 5
            return sorted(result, key=lambda x: x['wpm'], reverse=True)[:5]
        except FileNotFoundError:
            return []
        except Exception as e:
            print(f"Error generating leaderboard: {e}")
            return []

    def start_tournament(self):
        self.current_round = 1
        self.start_round()

    def start_round(self):
        self.scores.clear()
        self.game_state = 'countdown'
        self.difficulty = ['easy', 'medium', 'hard'][min(self.current_round - 1, 2)]
        self.current_text = random.choice(self.texts[self.difficulty])
        self.broadcast({
            'action': 'countdown',
            'round': self.current_round,
            'text': self.current_text,
            'difficulty': self.difficulty
        })
        threading.Thread(target=self.countdown_timer).start()

    def countdown_timer(self):
        for i in range(5, -1, -1):
            self.broadcast({'action': 'countdown_update', 'seconds': i})
            time.sleep(1)
        self.game_state = 'typing'
        self.broadcast({'action': 'start_typing', 'start_time': time.time()})

    def end_round(self):
        self.game_state = 'results'
        if not self.scores:
            self.broadcast({'action': 'game_over', 'winner': None, 'leaderboard': self.get_leaderboard()})
            return

        slowest = min(self.scores.items(), key=lambda x: x[1]['wpm'])
        slowest_username = slowest[0]
        results = {
            'action': 'results',
            'round': self.current_round,
            'scores': self.scores,
            'eliminated': slowest_username if self.current_round == 1 else None,
            'leaderboard': self.get_leaderboard()
        }
        self.broadcast(results)

        if self.current_round == 1:
            # Round 1: Eliminate the slowest player
            if slowest_username in self.clients:
                try:
                    self.clients[slowest_username].close()
                except:
                    pass
                del self.clients[slowest_username]
            self.current_round += 1
            time.sleep(2)
            self.start_round()
        elif self.current_round == 2:
            # Round 2: Declare the winner and end the game
            winner = max(self.scores.items(), key=lambda x: x[1]['wpm'])[0] if self.scores else None
            self.broadcast({
                'action': 'game_over',
                'winner': winner,
                'leaderboard': self.get_leaderboard()
            })
            for client_socket in list(self.clients.values()):
                try:
                    client_socket.close()
                except:
                    pass
            self.clients.clear()
            self.game_state = 'waiting'

    def run(self):
        while True:
            try:
                client_socket, addr = self.server.accept()
                print(f"New connection from {addr}")
                threading.Thread(target=self.handle_client, args=(client_socket,), daemon=True).start()
            except Exception as e:
                print(f"Server error: {e}")
                break
        self.server.close()

if __name__ == "__main__":
    server = TypeRacerServer()
    try:
        server.run()
    except KeyboardInterrupt:
        print("Shutting down server...")
        server.server.close()
        