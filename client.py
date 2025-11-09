import socket
import threading
import json
import tkinter as tk
from tkinter import messagebox
import struct

class TypeRacerClient:
    def __init__(self):
        self.client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.client.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.client.connect(('127.0.0.1', 9999))  # Change to server IP if not local
        except Exception as e:
            print(f"Failed to connect to server: {e}")
            messagebox.showerror("Error", "Failed to connect to server")
            return
        self.username = None
        self.setup_gui()

    def setup_gui(self):
        self.root = tk.Tk()
        self.root.title("TypeRacer Tournament")
        self.root.geometry("700x600")

        # Login frame
        self.auth_frame = tk.Frame(self.root)
        self.auth_frame.pack(pady=10)
        tk.Label(self.auth_frame, text="Player Name", font=("Arial", 12)).grid(row=0, column=0, padx=5, pady=5)
        self.username_entry = tk.Entry(self.auth_frame, font=("Arial", 12))
        self.username_entry.grid(row=0, column=1, padx=5, pady=5)
        tk.Button(self.auth_frame, text="Join Game", command=self.login, font=("Arial", 12)).grid(row=1, column=0, columnspan=2, pady=10)

        # Game frame
        self.game_frame = tk.Frame(self.root)
        # Game status
        self.status_frame = tk.Frame(self.game_frame)
        self.status_frame.pack(pady=5)
        tk.Label(self.status_frame, text="Round:", font=("Arial", 14)).grid(row=0, column=0, padx=5)
        self.round_label = tk.Label(self.status_frame, text="Waiting...", font=("Arial", 14))
        self.round_label.grid(row=0, column=1, padx=5)
        tk.Label(self.status_frame, text="Difficulty:", font=("Arial", 14)).grid(row=1, column=0, padx=5)
        self.difficulty_label = tk.Label(self.status_frame, text="", font=("Arial", 14))
        self.difficulty_label.grid(row=1, column=1, padx=5)
        tk.Label(self.status_frame, text="Countdown:", font=("Arial", 14)).grid(row=2, column=0, padx=5)
        self.countdown_label = tk.Label(self.status_frame, text="", font=("Arial", 14))
        self.countdown_label.grid(row=2, column=1, padx=5)

        # Text to type
        tk.Label(self.game_frame, text="Text to Type:", font=("Arial", 14)).pack(pady=5)
        self.text_display = tk.Label(self.game_frame, text="", font=("Arial", 12), wraplength=600, justify="center")
        self.text_display.pack(pady=5)
        self.typing_entry = tk.Entry(self.game_frame, width=60, font=("Arial", 12), state='disabled')
        self.typing_entry.pack(pady=10)
        self.typing_entry.bind('<Return>', self.submit_typing)

        # Results frame
        self.results_frame = tk.Frame(self.game_frame)
        self.results_frame.pack(pady=10, fill="both")
        tk.Label(self.results_frame, text="Round Results:", font=("Arial", 14, "bold")).pack()
        self.results_text = tk.Text(self.results_frame, height=5, width=60, font=("Arial", 12))
        self.results_text.pack()

        # Leaderboard frame
        self.leaderboard_frame = tk.Frame(self.game_frame)
        self.leaderboard_frame.pack(pady=10, fill="both")
        tk.Label(self.leaderboard_frame, text="Leaderboard:", font=("Arial", 14, "bold")).pack()
        self.leaderboard_text = tk.Text(self.leaderboard_frame, height=5, width=60, font=("Arial", 12))
        self.leaderboard_text.pack()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        threading.Thread(target=self.receive_messages, daemon=True).start()
        self.root.mainloop()

    def send_message(self, message):
        try:
            msg = json.dumps(message).encode('utf-8')
            length = len(msg)
            self.client.send(struct.pack('!I', length))
            self.client.send(msg)
        except:
            pass

    def receive_message(self):
        try:
            length_data = self.client.recv(4)
            if not length_data:
                return None
            length = struct.unpack('!I', length_data)[0]
            data = b""
            while len(data) < length:
                packet = self.client.recv(length - len(data))
                if not packet:
                    return None
                data += packet
            return json.loads(data.decode('utf-8'))
        except:
            return None

    def login(self):
        username = self.username_entry.get()
        if username:
            self.send_message({
                'action': 'login',
                'username': username
            })
        else:
            messagebox.showerror("Error", "Enter a player name")

    def receive_messages(self):
        while True:
            packet = self.receive_message()
            if not packet:
                self.root.after(0, lambda: messagebox.showerror("Error", "Disconnected from server"))
                break
            action = packet.get('action')

            if action == 'login':
                if packet['status'] == 'success':
                    self.username = self.username_entry.get()
                    self.root.after(0, lambda: self.auth_frame.pack_forget())
                    self.root.after(0, lambda: self.game_frame.pack(pady=10, fill="both", expand=True))
                else:
                    self.root.after(0, lambda: messagebox.showerror("Error", packet.get('message', "Invalid player name")))

            elif action == 'countdown':
                self.root.after(0, lambda: self.round_label.config(text=f"Round {packet['round']}"))
                self.root.after(0, lambda: self.difficulty_label.config(text=packet['difficulty'].capitalize()))
                self.root.after(0, lambda: self.text_display.config(text=packet['text']))
                self.root.after(0, lambda: self.typing_entry.config(state='disabled'))
                self.root.after(0, lambda: self.results_text.delete(1.0, tk.END))

            elif action == 'countdown_update':
                self.root.after(0, lambda: self.countdown_label.config(text=f"{packet['seconds']} seconds"))

            elif action == 'start_typing':
                self.root.after(0, lambda: self.countdown_label.config(text="Go!"))
                self.root.after(0, lambda: self.typing_entry.config(state='normal'))
                self.root.after(0, lambda: self.typing_entry.delete(0, tk.END))
                self.start_time = packet['start_time']

            elif action == 'results':
                self.root.after(0, lambda: self.results_text.delete(1.0, tk.END))
                results = packet['scores']
                text = f"Round {packet['round']} Results:\n"
                for username, score in results.items():
                    text += f"{username}: WPM={score['wpm']:.2f}, Accuracy={score['accuracy']:.2f}%\n"
                if packet['eliminated']:
                    text += f"Eliminated: {packet['eliminated']}\n"
                self.root.after(0, lambda: self.results_text.insert(tk.END, text))
                self.root.after(0, lambda: self.update_leaderboard(packet['leaderboard']))
                self.root.after(0, lambda: self.typing_entry.config(state='disabled'))

            elif action == 'game_over':
                self.root.after(0, lambda: self.results_text.delete(1.0, tk.END))
                winner = packet['winner']
                self.root.after(0, lambda: self.results_text.insert(tk.END, f"Game Over! Winner: {winner}\n"))
                self.root.after(0, lambda: self.update_leaderboard(packet['leaderboard']))
                self.root.after(0, lambda: self.typing_entry.config(state='disabled'))
                self.root.after(0, lambda: messagebox.showinfo("Game Over", f"Winner: {winner}"))
        try:
            self.client.close()
        except:
            pass

    def update_leaderboard(self, leaderboard):
        self.leaderboard_text.delete(1.0, tk.END)
        for entry in leaderboard:
            self.leaderboard_text.insert(tk.END,
                f"{entry['username']}: WPM={entry['wpm']:.2f}, Accuracy={entry['accuracy']:.2f}%\n")

    def submit_typing(self, event):
        if self.typing_entry['state'] == 'normal':
            typed_text = self.typing_entry.get()
            self.send_message({
                'action': 'typing',
                'typed_text': typed_text,
                'start_time': self.start_time
            })
            self.typing_entry.config(state='disabled')

    def on_closing(self):
        try:
            self.client.close()
        except:
            pass
        self.root.destroy()

if __name__ == "__main__":
    TypeRacerClient()