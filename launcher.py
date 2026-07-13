# launcher.py
import sys
import os
import time
import webbrowser
import threading
import socket
import tkinter as tk
from tkinter import ttk, messagebox


def is_port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(('127.0.0.1', port))
            return True
        except OSError:
            return False


def wait_for_server(port, timeout=30):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=1):
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.5)
    return False


class DrinksDepotApp:
    def __init__(self):
        self.port = 5000
        self.url = f"http://127.0.0.1:{self.port}"

        self.root = tk.Tk()
        self.root.title("Drinks Depot Manager")
        self.root.geometry("450x320")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)

        self._build_ui()

    def _build_ui(self):
        # Header
        header = tk.Frame(self.root, bg='#1a1a2e', height=70)
        header.pack(fill='x')
        header.pack_propagate(False)
        tk.Label(header, text="🍺 Drinks Depot Manager",
                 font=("Segoe UI", 15, "bold"),
                 bg='#1a1a2e', fg='white').pack(expand=True)

        # Status area
        self.status_icon = tk.Label(self.root, text="⏳",
                                    font=("Segoe UI", 28),
                                    bg='#f5f6fa')
        self.status_icon.pack(pady=(15, 5))

        self.status = tk.Label(self.root, text="Starting server...",
                               font=("Segoe UI", 11),
                               bg='#f5f6fa', fg="#333")
        self.status.pack()

        self.progress = ttk.Progressbar(self.root, mode='indeterminate',
                                        length=300)
        self.progress.pack(pady=15)
        self.progress.start(10)

        # Buttons
        btn_frame = tk.Frame(self.root, bg='#f5f6fa')
        btn_frame.pack(pady=10)

        self.open_btn = tk.Button(
            btn_frame, text="🌐  Open in Browser",
            command=self.open_browser,
            bg="#28a745", fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=15, pady=8, relief='flat',
            cursor='hand2', state='disabled'
        )
        self.open_btn.pack(side='left', padx=5)

        tk.Button(
            btn_frame, text="❌  Stop & Exit",
            command=self.quit_app,
            bg="#dc3545", fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=15, pady=8, relief='flat',
            cursor='hand2'
        ).pack(side='left', padx=5)

        # Info footer
        info = tk.Label(
            self.root,
            text=("Keep this window open while using the app.\n"
                  "Data saved in AppData/DrinksDepot/"),
            font=("Segoe UI", 8), fg='#888', bg='#f5f6fa',
            justify='center'
        )
        info.pack(side='bottom', pady=8)

        # Start after UI renders
        self.root.after(500, self.startup)

    def set_status(self, icon, message, color='#333'):
        self.status_icon.config(text=icon)
        self.status.config(text=message, fg=color)

    def startup(self):
        if not is_port_free(self.port):
            self.set_status('⚠️',
                f'Port {self.port} is already in use.',
                '#dc3545')
            self.progress.stop()
            messagebox.showerror(
                "Port Busy",
                f"Port {self.port} is already in use.\n"
                "Close any other running instance and try again."
            )
            return

        threading.Thread(target=self.start_server, daemon=True).start()
        threading.Thread(target=self.wait_and_ready, daemon=True).start()

    def start_server(self):
        try:
            from app import run_production_server
            run_production_server(port=self.port)
        except Exception as e:
            print(f"Server error: {e}")
            self.root.after(0, lambda: self.set_status(
                '❌', f'Server error: {e}', '#dc3545'))

    def wait_and_ready(self):
        if wait_for_server(self.port, timeout=30):
            self.root.after(0, self.on_ready)
        else:
            self.root.after(0, self.on_timeout)

    def on_ready(self):
        self.progress.stop()
        self.progress.config(mode='determinate', value=100)
        self.set_status('✅', f'Running at {self.url}', '#28a745')
        self.open_btn.config(state='normal')
        webbrowser.open(self.url)

    def on_timeout(self):
        self.progress.stop()
        self.set_status('❌', 'Server failed to start.', '#dc3545')
        messagebox.showerror(
            "Startup Failed",
            "The server did not start within 30 seconds.\n"
            "Try restarting the application."
        )

    def open_browser(self):
        webbrowser.open(self.url)

    def quit_app(self):
        if messagebox.askyesno("Exit",
                "Stop the server and close?\n"
                "Make sure to close the browser tab first."):
            self.root.destroy()
            os._exit(0)  # Force full exit including background threads

    def run(self):
        self.root.mainloop()


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(
                ctypes.windll.kernel32.GetConsoleWindow(), 0
            )
        except Exception:
            pass

    DrinksDepotApp().run()


if __name__ == "__main__":
    main()