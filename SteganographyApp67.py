# Final upgraded Steganography app with Voice Assistant, Secure Folder, and Auto Compression
import ttkbootstrap as tb
from ttkbootstrap.constants import *
from tkinter import filedialog, simpledialog, messagebox, Canvas, TOP, BOTTOM, LEFT, RIGHT, X, Y, BOTH, CENTER, WORD, END
from PIL import Image, ImageTk, ImageDraw
import time
import pyttsx3
from cryptography.fernet import Fernet
import base64
import os
import threading
import secrets
import string
import sys
import sqlite3
import wave
import struct
import numpy as np
import qrcode
import zlib
import tempfile
import shutil

# Optional: Drag & Drop support
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_AVAILABLE = True
except Exception:
    DND_AVAILABLE = False

# Ensure these packages are installed:
# pip install ttkbootstrap Pillow pyttsx3 cryptography tkinterdnd2 qrcode numpy

# Global root reference (used for clipboard access)
root = None

# Simple helper: derive a 32-byte key from password for Fernet
from hashlib import pbkdf2_hmac

def derive_fernet_key(password: str, salt: bytes = b'appsalt', iterations: int = 100000) -> bytes:
    k = pbkdf2_hmac('sha256', password.encode(), salt, iterations, dklen=32)
    return base64.urlsafe_b64encode(k)


# ---------- STEGANOGRAPHY LOGIC (extended with compression) ----------
class Steganography:
    @staticmethod
    def generate_output_filename(image_path, suffix="SECURE"):
        dir_name = os.path.dirname(image_path)
        base_name = os.path.basename(image_path).split('.')[0]
        # ALWAYS save as PNG to ensure LSB changes are preserved (lossless format)
        return os.path.join(dir_name, f"{base_name}_{suffix}_{int(time.time())}.png")

    @staticmethod
    def get_max_capacity(image_path):
        try:
            img = Image.open(image_path)
            # Capacity is (Width * Height * 3 channels) / 8 bits per byte, minus 1 for the null terminator
            return (img.width * img.height * 3) // 8 - 1
        except Exception:
            return 0

    @staticmethod
    def encrypt_message(message: bytes, password: str) -> bytes:
        key = derive_fernet_key(password)
        f = Fernet(key)
        return f.encrypt(message)

    @staticmethod
    def decrypt_message(encrypted: bytes, password: str) -> bytes:
        key = derive_fernet_key(password)
        f = Fernet(key)
        return f.decrypt(encrypted)

    @staticmethod
    def compress_bytes(data: bytes) -> bytes:
        try:
            return zlib.compress(data)
        except:
            return data

    @staticmethod
    def decompress_bytes(data: bytes) -> bytes:
        try:
            return zlib.decompress(data)
        except:
            return data

    @staticmethod
    def encode(image_path, message, output_path, password=None, progress_callback=None, status_callback=None):
        """
        Now compresses the message bytes before optional encryption, then embeds via LSB.
        Uses latin1 decoding to map arbitrary bytes into str for the existing LSB routine.
        """
        if status_callback: status_callback("Initializing secure encoding protocol...")
        try:
            img = Image.open(image_path).convert("RGBA")
        except FileNotFoundError:
            if status_callback: status_callback("Error: Host image file not found.")
            messagebox.showerror("Error", "Host image file not found.")
            return

        # Convert message to bytes and compress
        orig_bytes = message.encode('utf-8')
        compressed = Steganography.compress_bytes(orig_bytes)

        # If password provided, encrypt the compressed bytes
        payload_bytes = compressed
        if password:
            if status_callback: status_callback("Encrypting data payload...")
            try:
                payload_bytes = Steganography.encrypt_message(compressed, password)
            except Exception as e:
                messagebox.showerror("Encryption Error", f"Failed to encrypt payload: {e}")
                if status_callback: status_callback("Encryption failed.")
                return

        # Append a null terminator byte to indicate end (0)
        payload_bytes += b'\x00'

        # Map bytes to latin1 string so existing byte->bit logic stays unchanged
        message_str = payload_bytes.decode('latin1')

        pixels = img.load()

        byte_data = bytearray(message_str.encode('latin1'))

        max_bytes = Steganography.get_max_capacity(image_path)
        if len(byte_data) - 1 > max_bytes:
            messagebox.showerror("System Alert", f"⚠️ Payload too large! Max capacity: {max_bytes} bytes. Current payload: {len(byte_data)-1} bytes.")
            if status_callback: status_callback("Encoding terminated: Capacity breach detected.")
            return

        data_index = 0
        bit_index = 0
        total_pixels = img.width * img.height

        if status_callback: status_callback("Embedding data via LSB algorithm...")

        for y in range(img.height):
            for x in range(img.width):
                if data_index >= len(byte_data):
                    img.save(output_path, format="PNG")
                    if progress_callback: progress_callback(100)
                    if status_callback: status_callback(f"Encoding complete. Covert message secured to: {os.path.basename(output_path)}")
                    messagebox.showinfo("Success", f"✅ Data successfully hidden!\nOutput: {os.path.basename(output_path)}")
                    return

                r, g, b, a = pixels[x, y]
                pixel_colors = [r, g, b]

                for color_index in range(3):
                    if data_index >= len(byte_data):
                        break

                    color_value = pixel_colors[color_index]
                    bit = (byte_data[data_index] >> bit_index) & 1
                    color_value = (color_value & 0xFE) | bit

                    pixel_colors[color_index] = color_value

                    bit_index += 1
                    if bit_index == 8:
                        bit_index = 0
                        data_index += 1

                r, g, b = pixel_colors
                pixels[x, y] = (r, g, b, a)

                if progress_callback:
                    current_pixel = y * img.width + x + 1
                    progress_callback(int(current_pixel / total_pixels * 100))

        img.save(output_path, format="PNG")
        if progress_callback: progress_callback(100)
        if status_callback: status_callback(f"Encoding complete. Covert message secured to: {os.path.basename(output_path)}")
        messagebox.showinfo("Success", f"✅ Data successfully hidden!\nOutput: {os.path.basename(output_path)}")

    @staticmethod
    def decode(image_path, password=None, status_callback=None):
        """
        Decodes LSB, then attempts decryption (if password) and decompression (gzip).
        If decompression fails, returns raw result — robust for backwards compatibility.
        """
        if status_callback: status_callback("Initiating covert data extraction...")
        try:
            img = Image.open(image_path).convert("RGBA")
        except FileNotFoundError:
            if status_callback: status_callback("Error: Encoded image file not found.")
            messagebox.showerror("Error", "Encoded image file not found.")
            return ""

        pixels = img.load()

        bits = []
        for y in range(img.height):
            for x in range(img.width):
                r, g, b, a = pixels[x, y]
                for color in (r, g, b):
                    bits.append(color & 1)

        if status_callback: status_callback("Reconstructing byte stream and identifying termination sequence...")

        bytes_list = []
        message_found = False
        for i in range(0, len(bits), 8):
            byte = 0
            for bit_pos in range(8):
                if i + bit_pos < len(bits):
                    byte |= (bits[i + bit_pos] << bit_pos)

            if byte == 0:
                message_found = True
                break
            bytes_list.append(byte)

        if not message_found:
            messagebox.showwarning("System Alert", "⚠️ No hidden payload detected (null terminator missing).")
            if status_callback: status_callback("Decoding failed: Termination sequence not found.")
            return ""

        # Reconstruct payload bytes
        payload_bytes = bytes(bytes_list)

        # Try decryption if password provided
        working_bytes = payload_bytes
        if password:
            if status_callback: status_callback("Attempting decryption with provided key...")
            try:
                working_bytes = Steganography.decrypt_message(payload_bytes, password)
            except Exception:
                messagebox.showerror("Authentication Failed", "❌ Invalid decryption key or corrupted payload.")
                if status_callback: status_callback("Decoding aborted: Decryption failed.")
                return ""

        # Try decompression (if it was compressed)
        try:
            decompressed = Steganography.decompress_bytes(working_bytes)
            # If decompression returns same bytes (no change), it will still decode; decode as utf-8 if possible
            try:
                message = decompressed.decode('utf-8')
            except:
                # Fall back to latin1 decode if utf-8 fails
                message = decompressed.decode('latin1')
        except Exception:
            # Last resort: try to decode working_bytes directly
            try:
                message = working_bytes.decode('utf-8')
            except:
                message = working_bytes.decode('latin1')

        if message:
            if root:
                root.clipboard_clear()
                root.clipboard_append(message)
                root.update()

            # Text-to-Speech confirmation will be handled in GUI wrapper
            if status_callback: status_callback("Decoding complete. Message retrieved, copied, and verbalized.")
            return message
        else:
            messagebox.showwarning("System Alert", "⚠️ No extractable data found.")
            if status_callback: status_callback("Decoding failed: No extractable data.")
            return ""

    # ---------- Audio LSB (WAV) encode/decode (with compression support) ----------
    @staticmethod
    def encode_wav(input_wav_path, message, output_wav_path, password=None):
        # Read WAV
        wf = wave.open(input_wav_path, 'rb')
        params = wf.getparams()
        frames = wf.readframes(wf.getnframes())
        wf.close()

        # Convert to list of samples
        sample_width = params.sampwidth
        num_samples = len(frames) // sample_width
        fmt = '<' + 'h' * (num_samples) if sample_width == 2 else None
        if fmt is None:
            raise ValueError("Unsupported sample width for WAV LSB encode.")
        samples = list(struct.unpack(fmt, frames))

        # compress & optional encrypt
        orig_bytes = message.encode('utf-8')
        compressed = Steganography.compress_bytes(orig_bytes)
        payload = compressed
        if password:
            payload = Steganography.encrypt_message(compressed, password)

        payload += b'\x00'
        data = bytearray(payload)

        max_bytes = len(samples) // 8 - 1
        if len(data) - 1 > max_bytes:
            raise ValueError('Payload too large for WAV carrier')

        data_index = 0
        bit_index = 0
        for i in range(len(samples)):
            if data_index >= len(data):
                break
            sample = samples[i]
            bit = (data[data_index] >> bit_index) & 1
            sample = (sample & ~1) | bit
            samples[i] = sample
            bit_index += 1
            if bit_index == 8:
                bit_index = 0
                data_index += 1

        # Pack back
        out_frames = struct.pack(fmt, *samples)
        wf = wave.open(output_wav_path, 'wb')
        wf.setparams(params)
        wf.writeframes(out_frames)
        wf.close()

    @staticmethod
    def decode_wav(wav_path, password=None):
        wf = wave.open(wav_path, 'rb')
        params = wf.getparams()
        frames = wf.readframes(wf.getnframes())
        wf.close()

        sample_width = params.sampwidth
        num_samples = len(frames) // sample_width
        fmt = '<' + 'h' * num_samples if sample_width == 2 else None
        if fmt is None:
            return ''
        samples = list(struct.unpack(fmt, frames))

        bits = []
        for s in samples:
            bits.append(s & 1)

        bytes_list = []
        message_found = False
        for i in range(0, len(bits), 8):
            byte = 0
            for bit_pos in range(8):
                if i + bit_pos < len(bits):
                    byte |= (bits[i + bit_pos] << bit_pos)
            if byte == 0:
                message_found = True
                break
            bytes_list.append(byte)

        if not message_found:
            return ''

        payload_bytes = bytes(bytes_list)
        working = payload_bytes
        if password:
            working = Steganography.decrypt_message(payload_bytes, password)

        try:
            decompressed = Steganography.decompress_bytes(working)
            return decompressed.decode('utf-8')
        except:
            try:
                return working.decode('utf-8')
            except:
                return working.decode('latin1')


# ---------- SIMPLE KEY VAULT (sqlite + Fernet) ----------
class KeyVault:
    DB = os.path.join(os.path.expanduser('~'), '.steg_vault.sqlite')

    def __init__(self, master_password):
        self.master_password = master_password
        self.key = derive_fernet_key(master_password)
        self._ensure_db()

    def _ensure_db(self):
        conn = sqlite3.connect(KeyVault.DB)
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS keys (id INTEGER PRIMARY KEY, name TEXT UNIQUE, token BLOB)''')
        conn.commit()
        conn.close()

    def store(self, name, secret):
        f = Fernet(self.key)
        token = f.encrypt(secret.encode())
        conn = sqlite3.connect(KeyVault.DB)
        c = conn.cursor()
        c.execute('INSERT OR REPLACE INTO keys (name, token) VALUES (?, ?)', (name, token))
        conn.commit()
        conn.close()

    def retrieve(self, name):
        conn = sqlite3.connect(KeyVault.DB)
        c = conn.cursor()
        c.execute('SELECT token FROM keys WHERE name=?', (name,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        f = Fernet(self.key)
        return f.decrypt(row[0]).decode()

    def list_keys(self):
        conn = sqlite3.connect(KeyVault.DB)
        c = conn.cursor()
        c.execute('SELECT name FROM keys')
        rows = [r[0] for r in c.fetchall()]
        conn.close()
        return rows


# ---------- GUI ----------
class SteganographyApp(tb.Window):

    # ------------------ VAULT LOGIN FUNCTION ------------------
    def _maybe_init_vault(self):
        try:
            ans = messagebox.askyesno("Key Vault", "Do you want to enable Encrypted Key Vault? (Recommended)")
            if ans:
                mp = simpledialog.askstring("Vault Master Password", "Enter a master password for the key vault:", show='*')
                if mp:
                    self.vault = KeyVault(mp)
                    # safe update: if status_var exists use it, else skip
                    try:
                        self.update_status("🔐 Key Vault Enabled Successfully.")
                    except Exception:
                        pass
                else:
                    self.vault = None
                    try:
                        self.update_status("Key Vault Skipped (No password provided).")
                    except Exception:
                        pass
            else:
                self.vault = None
        except Exception:
            self.vault = None
            try:
                self.update_status("Key Vault initialization failed.")
            except Exception:
                pass

    def __init__(self, title="🕵️ CovertComm: Advanced Steganography Protocol", themename="darkly"):
        global root
        root = self
        super().__init__(themename=themename)
        self.title(title)
        self.geometry("1200x900")
        self.resizable(False, False)

        # Vault master password (state)
        self.vault = None

        # UI variable states (must be created before calling vault initializer)
        self.encode_image_path = tb.StringVar(value="No host image selected.")
        self.decode_image_path = tb.StringVar(value="No encoded image selected.")
        self.capacity_var = tb.StringVar(value="Max Payload: N/A")
        self.status_var = tb.StringVar(value="System Initialized. Awaiting Protocol.")
        self.log_data = []

        # Now initialize vault prompt (uses update_status safely)
        self._maybe_init_vault()

        # Voice engine and secure-folder state
        self.voice_engine = None
        self._init_voice_engine()

        self.secure_folder_path = None   # path to secure folder, set by user
        self.secure_folder_key = None    # derived key bytes for Fernet encryption of files in secure folder

        # For batch mode
        self.batch_files = []

        self.encode_img_ref = None
        self.decode_img_ref = None

        # Track last output for secure-folder convenience
        self.last_output_path = None

        # Theme Switcher must be initialized before other widgets use the style
        # (your code originally expected this function; keep it if present)
        if hasattr(self, "_add_theme_switcher"):
            try:
                self._add_theme_switcher()
            except Exception:
                # if original implementation missing or fails, ignore and continue
                pass

        # animation background (optional, non-intrusive)
        try:
            self._animate_background()
        except Exception:
            pass

        # Main Notebook (Tabbed Interface)
        self.notebook = tb.Notebook(self)
        self.notebook.pack(pady=15, padx=15, fill="both", expand=True)

        # Tabs
        self.encode_tab = tb.Frame(self.notebook, padding=10)
        self.decode_tab = tb.Frame(self.notebook, padding=10)
        self.tools_tab = tb.Frame(self.notebook, padding=10)

        # Prepare icons for tabs
        self.lock_icon = self._get_placeholder_icon('lock', size=(18, 18))
        self.unlock_icon = self._get_placeholder_icon('unlock', size=(18, 18))
        self.eye_open_icon = self._get_placeholder_icon('eye_open', size=(20, 20))
        self.eye_closed_icon = self._get_placeholder_icon('eye_closed', size=(20, 20))

        self.notebook.add(self.encode_tab, text="< 🔒 ENCODE DATA >", compound=LEFT, image=self.lock_icon)
        self.notebook.add(self.decode_tab, text="< 🔓 DECODE DATA >", compound=LEFT, image=self.unlock_icon)
        self.notebook.add(self.tools_tab, text="< 🛠️ TOOLS >", compound=LEFT)

        self._build_encode_tab()
        self._build_decode_tab()
        self._build_tools_tab()

        # Global Status Bar
        self.status_label = tb.Label(self, textvariable=self.status_var, anchor='w', bootstyle="info", font=('Consolas', 11, 'bold'))
        self.status_label.pack(side=BOTTOM, fill=X, ipady=10, padx=5, pady=5)

        # Operation Log Button
        tb.Button(self, text="🧾 View Operation Log", bootstyle="info-outline", command=self._show_log).pack(side=BOTTOM, pady=5)

    # Voice initialization
    def _init_voice_engine(self):
        try:
            self.voice_engine = pyttsx3.init()
            self.voice_engine.setProperty('rate', 150)
            self.voice_engine.setProperty('volume', 0.85)
            voices = self.voice_engine.getProperty('voices')
            # choose a neutral voice if available
            self.voice_engine.setProperty('voice', voices[0].id if voices else None)
        except Exception:
            self.voice_engine = None

    def speak(self, text):
        """Non-blocking speak using a thread."""
        if not self.voice_engine:
            return
        def job():
            try:
                self.voice_engine.say(text)
                self.voice_engine.runAndWait()
            except:
                pass
        threading.Thread(target=job, daemon=True).start()

    def _get_placeholder_icon(self, icon_name, size=(16, 16)):
        img = Image.new('RGBA', size, color=(0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        if icon_name == 'lock':
            d.rectangle((4, 4, 12, 12), fill='#E74C3C', outline='#C0392B', width=1)
            d.line((6, 5, 6, 8), fill='#2C3E50', width=2)
            d.line((10, 5, 10, 8), fill='#2C3E50', width=2)
        elif icon_name == 'unlock':
            d.rectangle((4, 4, 12, 12), fill='#2ECC71', outline='#27AE60', width=1)
            d.line((6, 5, 6, 8), fill='#2C3E50', width=2)
            d.line((10, 5, 10, 8), fill='#2C3E50', width=2)
        elif icon_name == 'eye':
            d.ellipse((2, 5, 14, 11), fill='#8E44AD', outline='#9B59B6', width=1)
            d.ellipse((6, 7, 10, 9), fill='#FFFFFF', outline='#FFFFFF', width=1)
        elif icon_name == 'eye_open':
            d.arc((2, 4, 14, 12), 180, 0, fill='#FFFFFF', width=2)
            d.arc((2, 4, 14, 12), 0, 180, fill='#FFFFFF', width=2)
            d.ellipse((6, 6, 10, 10), fill='#3498DB')
        elif icon_name == 'eye_closed':
            d.line((2, 8, 14, 8), fill='#FFFFFF', width=2)
            d.line((4, 4, 12, 12), fill='#E74C3C', width=1)

        return ImageTk.PhotoImage(img)

    def update_status(self, message):
        timestamp = time.strftime('%H:%M:%S')
        # safe append
        try:
            self.status_var.set(f"[{timestamp}] >_ {message}")
        except Exception:
            pass
        try:
            self.log_data.append(f"[{timestamp}] {message}")
        except Exception:
            pass
        try:
            self.update_idletasks()
        except Exception:
            pass

    # ----------------- Build Tabs -----------------
    def _build_encode_tab(self):
        main_frame = tb.Frame(self.encode_tab, bootstyle="dark")
        main_frame.pack(fill="both", expand=True)

        # Left controls (scrollable)
        scroll_container = tb.Frame(main_frame)
        scroll_container.pack(side=LEFT, fill=Y, padx=10, pady=10)

        canvas = tb.Canvas(scroll_container, highlightthickness=0, width=520)
        scrollbar = tb.Scrollbar(scroll_container, orient="vertical", command=canvas.yview, bootstyle="primary-round")
        scrollbar.pack(side=RIGHT, fill=Y)
        canvas.pack(side=LEFT, fill=BOTH, expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)

        control_frame = tb.Frame(canvas, bootstyle="primary", padding=15)
        canvas_window = canvas.create_window((0, 0), window=control_frame, anchor="nw")
        control_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind('<Configure>', lambda e: canvas.itemconfig(canvas_window, width=e.width))

        # Right preview
        preview_frame = tb.Frame(main_frame, relief="flat", padding=15, bootstyle="secondary")
        preview_frame.pack(side=RIGHT, fill=BOTH, expand=True, padx=10, pady=10)

        tb.Label(preview_frame, text="[ HOST IMAGE PREVIEW ]", bootstyle="info", font=('Consolas', 14, 'bold')).pack(pady=(0, 15))
        self.preview_box = tb.Frame(preview_frame, relief='raised', borderwidth=2, bootstyle="dark")
        self.preview_box.pack(fill=BOTH, expand=True, padx=10, pady=10)

        self.default_img_placeholder = self._get_placeholder_icon('eye', size=(150, 150))
        self.encode_image_label = tb.Label(self.preview_box, text="SELECT IMAGE (PNG, JPG, BMP)\nFOR COVERT OPERATION\n\n[ PNG RECOMMENDED FOR LOSSLESS LSB ]", bootstyle="primary",
                                         font=('Consolas', 12, 'italic'), image=self.default_img_placeholder, compound=TOP, padding=20)
        self.encode_image_label.image = self.default_img_placeholder
        self.encode_image_label.pack(expand=True, fill=BOTH)

        # Drag & Drop support (if available)
        if DND_AVAILABLE:
            try:
                self.encode_image_label.drop_target_register(DND_FILES)
                self.encode_image_label.dnd_bind('<<Drop>>', self._drop_image_file)
                self.update_status('Drag & Drop enabled for encode preview')
            except Exception:
                self.update_status('Drag & Drop initialization failed')

        # Controls inside control_frame
        tb.Label(control_frame, text="<< ENCRYPTION INTERFACE >>", bootstyle="light", font=('Consolas', 16, 'bold')).pack(pady=(5, 15))

        tb.Label(control_frame, text="1. Select Covert Medium", bootstyle="info", font=('Consolas', 11, 'bold')).pack(anchor='w', pady=(5, 5))
        file_row = tb.Frame(control_frame)
        file_row.pack(fill=X, pady=5)
        tb.Entry(file_row, textvariable=self.encode_image_path, width=32, state='readonly', bootstyle="info").pack(side=LEFT, fill=X, expand=True, ipady=2)
        tb.Button(file_row, text="Browse 📂", command=lambda: self._encode_action_thread(select_only=True), bootstyle="success", compound=LEFT).pack(side=RIGHT, padx=(5, 0))
        tb.Button(file_row, text="Batch Select", command=self._batch_select, bootstyle="primary-outline").pack(side=RIGHT, padx=(5,0))

        tb.Label(control_frame, textvariable=self.capacity_var, bootstyle="warning", font=('Consolas', 10, 'bold')).pack(anchor='w', pady=5)

        tb.Label(control_frame, text="2. Embed Secret Payload", bootstyle="info", font=('Consolas', 11, 'bold')).pack(anchor='w', pady=(15, 5))
        self.message_text = tb.Text(control_frame, height=8, width=60)
        self.message_text.pack(fill=X, pady=5)

        tb.Label(control_frame, text="3. Secure Transmission Key (Optional)", bootstyle="info", font=('Consolas', 11, 'bold')).pack(anchor='w', pady=(15, 5))
        password_row = tb.Frame(control_frame)
        password_row.pack(fill=X, pady=5)
        self.encode_password_entry = tb.Entry(password_row, width=35, show='*', bootstyle="secondary")
        self.encode_password_entry.pack(side=LEFT, fill=X, expand=True, ipady=2)
        self.show_key_button = tb.Button(password_row, image=self.eye_closed_icon, command=self._toggle_password_visibility, bootstyle="secondary-outline")
        self.show_key_button.image = self.eye_closed_icon
        self.show_key_button.pack(side=RIGHT, padx=(5, 0), ipady=2)

        # Password strength meter
        self.pw_strength = tb.Progressbar(control_frame, orient="horizontal", length=300, mode="determinate", bootstyle="success")
        self.pw_strength.pack(pady=(5,0), fill=X, padx=5)
        self.encode_password_entry.bind('<KeyRelease>', lambda e: self._update_pw_strength())

        tb.Button(control_frame, text="Generate Strong Key 🔐", command=self._generate_key, bootstyle="success", width=40).pack(pady=5)

        encode_button_frame = tb.Frame(control_frame)
        encode_button_frame.pack(pady=20, anchor='center')

        encode_btn = tb.Button(encode_button_frame, text="🔒 ENCODE COVERT DATA 🔒", bootstyle="warning-outline", width=40, padding=15, command=self._encode_action_thread, cursor="hand2")
        encode_btn.pack()
        self._apply_button_hover_effect(encode_btn)

        self.encode_progress = tb.Progressbar(control_frame, orient="horizontal", length=300, mode="determinate", bootstyle="success-striped")
        self.encode_progress.pack(pady=(5, 0), fill=X, padx=5)
        self.progress_label = tb.Label(control_frame, text="Progress: 0%", bootstyle="light", font=('Consolas', 10, 'bold'))
        self.progress_label.pack(pady=(0, 10))

        # LSB Visualize Button
        tb.Button(control_frame, text="Show LSB Heatmap (after encode)", command=self._manual_lsb_heatmap, bootstyle="info-outline").pack(pady=5)

    def _build_decode_tab(self):
        decode_main_frame = tb.Frame(self.decode_tab, bootstyle="dark")
        decode_main_frame.pack(fill="both", expand=True)

        decode_controls = tb.Frame(decode_main_frame, bootstyle="primary", padding=20)
        decode_controls.pack(fill=X, pady=10, padx=10)

        tb.Label(decode_controls, text="<< DECRYPTION INTERFACE >>", bootstyle="light", font=('Consolas', 16, 'bold')).grid(row=0, column=0, columnspan=2, pady=(5, 15), sticky='w')

        tb.Label(decode_controls, text="1. Select Encoded Medium (PNG, JPG, BMP)", bootstyle="info", font=('Consolas', 11, 'bold')).grid(row=1, column=0, columnspan=2, pady=(5, 5), sticky='w')
        file_row = tb.Frame(decode_controls)
        file_row.grid(row=2, column=0, columnspan=2, padx=5, pady=5, sticky='ew')
        tb.Entry(file_row, textvariable=self.decode_image_path, width=40, state='readonly', bootstyle="info").pack(side=LEFT, fill=X, expand=True, ipady=2)
        tb.Button(file_row, text="Browse 📁", command=lambda: self._decode_action_thread(select_only=True), bootstyle="success", compound=LEFT).pack(side=RIGHT, padx=(5, 0))

        tb.Label(decode_controls, text="2. Enter Decryption Key", bootstyle="info", font=('Consolas', 11, 'bold')).grid(row=3, column=0, columnspan=2, pady=(15, 5), sticky='w')
        self.decode_password_entry = tb.Entry(decode_controls, width=45, show='*', bootstyle="secondary")
        self.decode_password_entry.grid(row=4, column=0, columnspan=2, padx=5, pady=5, sticky='ew', ipady=2)

        decode_btn = tb.Button(decode_controls, text="🔑 DECODE COVERT DATA 🔑", bootstyle="warning-outline", width=40, padding=15, command=self._decode_action_thread, cursor="hand2")
        decode_btn.grid(row=5, column=0, columnspan=2, pady=20)
        self._apply_button_hover_effect(decode_btn)

        tb.Separator(decode_main_frame, bootstyle="info").pack(fill=X, pady=10, padx=10)
        tb.Label(decode_main_frame, text="[ RETRIEVED PAYLOAD ]", bootstyle="light", font=('Consolas', 14, 'bold')).pack(pady=(0, 10))

        self.decoded_text = tb.Text(decode_main_frame, height=12, width=90, state=DISABLED)
        self.decoded_text.pack(fill=BOTH, expand=True, padx=20, pady=5)

        btn_row = tb.Frame(decode_main_frame)
        btn_row.pack(pady=10)
        tb.Button(btn_row, text="💾 Save Decoded Text", bootstyle="success-outline", command=self._save_decoded_text).pack(side=LEFT, padx=5)
        tb.Button(btn_row, text="🔳 Generate QR from Message", bootstyle="info-outline", command=self._generate_qr_from_decoded).pack(side=LEFT, padx=5)

    def _build_tools_tab(self):
        tframe = tb.Frame(self.tools_tab, bootstyle='dark')
        tframe.pack(fill=BOTH, expand=True)

        tb.Label(tframe, text="TOOLS & EXTRA FEATURES", bootstyle='light', font=('Consolas', 14, 'bold')).pack(pady=10)

        tb.Button(tframe, text="Open Key Vault Manager", bootstyle='primary', command=self._open_vault_manager).pack(pady=5)

        # Secure Folder controls (B)
        sf_row = tb.Frame(tframe)
        sf_row.pack(pady=5, fill=X, padx=10)
        tb.Button(sf_row, text="🔐 Set Secure Folder", bootstyle="primary-outline", command=self._set_secure_folder).pack(side=LEFT, padx=5)
        tb.Button(sf_row, text="📁 Store Last Output to Secure Folder", bootstyle="success-outline", command=self._store_last_output_to_secure_folder).pack(side=LEFT, padx=5)

        tb.Label(tframe, text="Audio Steganography (WAV)", bootstyle='info', font=('Consolas', 12, 'bold')).pack(pady=10)
        audio_row = tb.Frame(tframe)
        audio_row.pack(pady=5)
        tb.Button(audio_row, text="Encode WAV...", command=self._encode_wav_action).pack(side=LEFT, padx=5)
        tb.Button(audio_row, text="Decode WAV...", command=self._decode_wav_action).pack(side=LEFT, padx=5)

    # ----------------- File selectors -----------------
    def _select_image_encode(self):
        image_path = filedialog.askopenfilename(title="Select Host Image", filetypes=[("Image files (PNG, JPG, BMP)", "*.png;*.jpg;*.jpeg;*.bmp"), ("PNG files (Recommended)", "*.png"), ("All files", "*.*")])
        if not image_path:
            return None
        self.encode_image_path.set(image_path)
        capacity = Steganography.get_max_capacity(image_path)
        self.capacity_var.set(f"Max Payload: {capacity:,} bytes (~{capacity // 7} words, {capacity} chars)")
        self.update_status(f"Host image '{os.path.basename(image_path)}' loaded. Capacity: {capacity:,} bytes.")
        self._update_preview(image_path, self.encode_image_label)
        return image_path

    def _batch_select(self):
        files = filedialog.askopenfilenames(title="Select images for batch encode", filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.bmp")])
        if not files:
            return
        self.batch_files = list(files)
        self.update_status(f"{len(self.batch_files)} files selected for batch encoding.")

    def _select_image_decode(self):
        image_path = filedialog.askopenfilename(title="Select Encoded Image to Decode", filetypes=[("Image files (Encoded)", "*.png;*.jpg;*.jpeg;*.bmp"), ("All files", "*.*")])
        if not image_path:
            return None
        self.decode_image_path.set(image_path)
        self.update_status(f"Encoded image '{os.path.basename(image_path)}' selected for decryption.")
        return image_path

    def _update_preview(self, image_path, label):
        try:
            img = Image.open(image_path)
            target_width = 500
            target_height = 500
            img.thumbnail((target_width, target_height), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            label.config(image=photo, text="", compound=NONE, anchor=CENTER)
            label.image = photo
        except Exception as e:
            label.config(text=f"Error loading image: {e}", image=self.default_img_placeholder, compound=TOP, bootstyle="danger")
            label.image = self.default_img_placeholder
            self.update_status("Error loading image for preview. Check file integrity.")

    def update_progress(self, value):
        self.encode_progress['value'] = value
        self.progress_label.config(text=f"Progress: {value}%")
        self.update_idletasks()

    # --- Threaded Actions ---
    def _encode_action_thread(self, select_only=False):
        if select_only:
            self._select_image_encode()
        else:
            t = threading.Thread(target=self._encode_action_impl)
            t.start()

    def _encode_action_impl(self):
        # Stealth mode: hide window temporarily
        stealth = messagebox.askyesno("Stealth Mode", "Hide application window while encoding? (recommended for privacy)")
        if stealth:
            try:
                self.withdraw()
            except:
                pass

        image_path = self.encode_image_path.get()
        if image_path == "No host image selected." or not os.path.exists(image_path):
            image_path = self._select_image_encode()
            if not image_path or not os.path.exists(image_path):
                self.update_status("Encoding aborted: Please select a valid host image.")
                messagebox.showerror("Input Error", "Please select a valid host image file.")
                try:
                    self.deiconify()
                except:
                    pass
                return

        message = self.message_text.get("1.0", END).strip()
        password = self.encode_password_entry.get().strip()
        if not message:
            messagebox.showerror("Input Error", "The secret message payload cannot be empty.")
            self.update_status("Encoding failed: Empty message payload.")
            try:
                self.deiconify()
            except:
                pass
            return

        # announce start
        self.update_status("Encoding initiated...")
        self.speak("Encoding sequence initiated. Securing covert payload.")

        # If batch files selected, do batch
        targets = self.batch_files if self.batch_files else [image_path]
        for target in targets:
            output_path = Steganography.generate_output_filename(target)
            try:
                Steganography.encode(target, message, output_path, password if password else None, self.update_progress, self.update_status)
                # remember last output path
                if os.path.exists(output_path):
                    self.last_output_path = output_path
                    try:
                        self.speak("Encoding operation complete. Message successfully embedded.")
                    except:
                        pass
                    try:
                        engine = pyttsx3.init()
                        engine.say("Data successfully hidden inside image. Operation complete.")
                        engine.runAndWait()
                    except:
                        pass
                    self._show_comparison(target, output_path)
            except Exception as e:
                messagebox.showerror("System Error", f"Fatal Encoding Error:\n{e}")
                self.update_status("Encoding terminated with error.")

        # Reset batch
        self.batch_files = []
        try:
            self.deiconify()
        except:
            pass
        self.encode_progress['value'] = 0
        self.progress_label.config(text="Progress: 0%")

    def _decode_action_thread(self, select_only=False):
        if select_only:
            self._select_image_decode()
        else:
            t = threading.Thread(target=self._decode_action_impl)
            t.start()

    def _decode_action_impl(self):
        image_path = self.decode_image_path.get()
        password = self.decode_password_entry.get().strip()
        if image_path == "No encoded image selected." or not os.path.exists(image_path):
            image_path = self._select_image_decode()
            if not image_path or not os.path.exists(image_path):
                self.update_status("Decoding aborted: Please select a valid encoded image.")
                messagebox.showerror("Input Error", "Please select a valid encoded image file.")
                return

        self.decoded_text.config(state="normal")
        self.decoded_text.delete("1.0", END)
        self.update_status("Decoding initiated...")
        self.speak("Decoding process has begun. Attempting payload recovery.")

        try:
            decoded_message = Steganography.decode(image_path, password if password else None, self.update_status)
            if decoded_message:
                self.decoded_text.insert(END, decoded_message)
                self.speak("Decoding successful. Covert message retrieved.")
            else:
                self.decoded_text.insert(END, "--- No covert payload retrieved ---")
        except Exception as e:
            messagebox.showerror("System Error", f"Fatal Decoding Error:\n{e}")
            self.update_status("Decoding terminated with error.")
            try:
                self.speak("Decoding terminated with error.")
            except:
                pass
        finally:
            self.decoded_text.config(state=DISABLED)

    # Dual Preview + Heatmap
    def _show_comparison(self, original_path, encoded_path):
        popup = tb.Toplevel(self)
        popup.title("Visual Comparison: Original vs Encoded")
        popup.geometry("1200x520")

        tb.Label(popup, text="Left: Original | Center: Encoded | Right: Pixel Difference Heatmap", bootstyle="info", font=('Consolas', 12, 'bold')).pack(pady=5)
        frame = tb.Frame(popup)
        frame.pack(fill=BOTH, expand=True, padx=10, pady=10)

        orig = Image.open(original_path).convert("RGBA")
        enc = Image.open(encoded_path).convert("RGBA")

        # create heatmap (red intensity)
        heat = Image.new("RGB", orig.size)
        for y in range(orig.height):
            for x in range(orig.width):
                r1, g1, b1, a1 = orig.getpixel((x, y))
                r2, g2, b2, a2 = enc.getpixel((x, y))
                diff = abs(r1 - r2) + abs(g1 - g2) + abs(b1 - b2)
                intensity = min(255, diff * 8)
                heat.putpixel((x, y), (intensity, 0, 0))

        orig.thumbnail((380, 380))
        enc.thumbnail((380, 380))
        heat.thumbnail((380, 380))

        tk_orig = ImageTk.PhotoImage(orig)
        tk_enc = ImageTk.PhotoImage(enc)
        tk_heat = ImageTk.PhotoImage(heat)

        for idx, image in enumerate([tk_orig, tk_enc, tk_heat]):
            lbl = tb.Label(frame, image=image)
            lbl.image = image
            lbl.grid(row=0, column=idx, padx=10)

        tb.Button(popup, text="Close", bootstyle="danger", command=popup.destroy).pack(pady=8)

    # Manual LSB heatmap (user triggered)
    def _manual_lsb_heatmap(self):
        path = self.encode_image_path.get()
        if not path or not os.path.exists(path):
            messagebox.showerror("Error", "Please select a source image first")
            return
        # For preview, we compare with itself — this helps user see LSB remainder (not ideal before encode)
        self._show_comparison(path, path)

    # Generate Random Secure Key Method
    def _generate_key(self):
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        key = ''.join(secrets.choice(alphabet) for _ in range(16))
        self.encode_password_entry.delete(0, END)
        self.encode_password_entry.insert(0, key)
        self.update_status("Generated strong encryption key automatically.")

    def _update_pw_strength(self):
        pw = self.encode_password_entry.get()
        score = 0
        if len(pw) >= 8: score += 30
        if any(c.islower() for c in pw): score += 20
        if any(c.isupper() for c in pw): score += 20
        if any(c.isdigit() for c in pw): score += 15
        if any(c in "!@#$%^&*()-_=+[]{};:,.<>?/" for c in pw): score += 15
        score = min(100, score)
        self.pw_strength['value'] = score

    # Toggle Password Visibility Method
    def _toggle_password_visibility(self):
        if self.encode_password_entry.cget('show') == '*':
            self.encode_password_entry.config(show='')
            self.show_key_button.config(image=self.eye_open_icon)
            self.show_key_button.image = self.eye_open_icon
            self.update_status("Encryption key is now visible.")
        else:
            self.encode_password_entry.config(show='*')
            self.show_key_button.config(image=self.eye_closed_icon)
            self.show_key_button.image = self.eye_closed_icon
            self.update_status("Encryption key is now hidden.")

    # Save Decoded Message Method
    def _save_decoded_text(self):
        decoded_text = self.decoded_text.get("1.0", END).strip()
        if not decoded_text or decoded_text.startswith("--- No covert"):
            messagebox.showwarning("Save Error", "No decoded text available to save.")
            return
        file_path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text Files", ".txt"), ("All Files", ".*")])
        if not file_path:
            return
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(decoded_text)
        messagebox.showinfo("Success", f"Decoded message saved successfully!\nPath: {file_path}")
        self.update_status(f"Decoded message saved to {file_path}")

    # Generate QR from decoded message
    def _generate_qr_from_decoded(self):
        text = self.decoded_text.get("1.0", END).strip()
        if not text:
            messagebox.showwarning("QR Error", "No decoded text to convert to QR.")
            return
        img = qrcode.make(text)
        savepath = filedialog.asksaveasfilename(defaultextension='.png', filetypes=[('PNG Files', '*.png')])
        if not savepath:
            return
        img.save(savepath)
        messagebox.showinfo("Saved", f"QR image saved to {savepath}")
        self.update_status(f"QR code generated and saved to {savepath}")

    # Vault manager UI
    def _open_vault_manager(self):
        if not self.vault:
            messagebox.showinfo("Vault", "Vault not enabled.")
            return
        popup = tb.Toplevel(self)
        popup.title("Key Vault Manager")
        popup.geometry('400x300')
        tb.Label(popup, text='Stored Keys', font=('Consolas', 12, 'bold')).pack(pady=5)
        listbox = tb.Listbox(popup)
        listbox.pack(fill=BOTH, expand=True, padx=10, pady=5)
        for name in self.vault.list_keys():
            listbox.insert(END, name)

        def add_key():
            name = simpledialog.askstring('Key name', 'Enter a friendly name for the key:')
            if not name: return
            secret = simpledialog.askstring('Secret', 'Enter the secret to store (will be encrypted):')
            if not secret: return
            self.vault.store(name, secret)
            listbox.insert(END, name)
            self.update_status(f'Key "{name}" stored in vault')

        def use_key():
            sel = listbox.curselection()
            if not sel: return
            name = listbox.get(sel[0])
            secret = self.vault.retrieve(name)
            if secret:
                self.encode_password_entry.delete(0, END)
                self.encode_password_entry.insert(0, secret)
                self.update_status(f'Key "{name}" loaded into password field')

        tb.Button(popup, text='Add Key', command=add_key).pack(side=LEFT, padx=10, pady=5)
        tb.Button(popup, text='Load Selected', command=use_key).pack(side=LEFT, padx=10, pady=5)

    # ---------------- WAV actions ----------------
    def _encode_wav_action(self):
        wav_in = filedialog.askopenfilename(title='Select WAV file to hide data in', filetypes=[('WAV files', '*.wav')])
        if not wav_in: return
        msg = simpledialog.askstring('Secret', 'Enter message to hide in WAV:')
        if not msg: return
        out = filedialog.asksaveasfilename(defaultextension='.wav')
        if not out: return
        pw = simpledialog.askstring('Optional Key', 'Enter optional encryption key (leave blank for none):', show='*')
        try:
            Steganography.encode_wav(wav_in, msg, out, pw if pw else None)
            messagebox.showinfo('Done', f'WAV saved to {out}')
        except Exception as e:
            messagebox.showerror('Error', str(e))

    def _decode_wav_action(self):
        wav = filedialog.askopenfilename(title='Select WAV file to decode', filetypes=[('WAV files', '*.wav')])
        if not wav: return
        pw = simpledialog.askstring('Optional Key', 'Enter optional encryption key (leave blank for none):', show='*')
        try:
            text = Steganography.decode_wav(wav, pw if pw else None)
            if text:
                messagebox.showinfo('Decoded', text)
                self.update_status('WAV decoded')
            else:
                messagebox.showwarning('No Data', 'No covert message found in WAV')
        except Exception as e:
            messagebox.showerror('Error', str(e))

    # Drag & Drop handler
    def _drop_image_file(self, event):
        try:
            data = event.data
            # tkinterdnd2 returns a string of filenames; take the first
            file_path = data.split() if isinstance(data, str) else [data]
            file_path = file_path[0].strip('{}')
            if os.path.exists(file_path):
                self.encode_image_path.set(file_path)
                capacity = Steganography.get_max_capacity(file_path)
                self.capacity_var.set(f"Max Payload: {capacity:,} bytes")
                self._update_preview(file_path, self.encode_image_label)
                self.update_status("Image loaded via Drag & Drop.")
            else:
                messagebox.showerror("Error", "Invalid dropped file path.")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ---------------- Secure Folder (B) ----------------
    def _set_secure_folder(self):
        """
        Create or set a secure folder where encoded outputs will be stored encrypted.
        User selects (or creates) a folder and provides a password. Files stored will be encrypted with Fernet derived from that password.
        """
        folder = filedialog.askdirectory(title="Select or create a folder to use as Secure Folder")
        if not folder:
            return
        pw = simpledialog.askstring("Secure Folder Password", "Enter password to encrypt files in this folder:", show='*')
        if not pw:
            messagebox.showwarning("Cancelled", "Secure folder not configured (no password entered).")
            return
        # create folder if not exist
        os.makedirs(folder, exist_ok=True)
        self.secure_folder_path = folder
        self.secure_folder_key = derive_fernet_key(pw)
        self.update_status(f"Secure folder set: {folder}")
        messagebox.showinfo("Secure Folder", f"Secure folder configured:\n{folder}\nFiles saved here will be encrypted with your password.")

    def _store_last_output_to_secure_folder(self):
        """
        Encrypt the last generated output image and store in secure folder.
        """
        if not self.last_output_path or not os.path.exists(self.last_output_path):
            messagebox.showwarning("No Output", "No output image found to store. Encode something first.")
            return
        if not self.secure_folder_path or not self.secure_folder_key:
            messagebox.showwarning("Secure Folder Not Set", "Please configure a secure folder first.")
            return
        try:
            with open(self.last_output_path, 'rb') as f:
                data = f.read()
            fernet = Fernet(self.secure_folder_key)
            token = fernet.encrypt(data)
            dest_name = os.path.basename(self.last_output_path) + '.enc'
            dest_path = os.path.join(self.secure_folder_path, dest_name)
            with open(dest_path, 'wb') as out:
                out.write(token)
            messagebox.showinfo("Stored", f"Output securely stored to:\n{dest_path}")
            self.update_status(f"Saved last output to secure folder: {dest_path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to store file: {e}")

    # ----------------- Operation Log -----------------
    def _show_log(self):
        popup = tb.Toplevel(self)
        popup.title("Operation Log")
        popup.geometry("600x400")
        tb.Label(popup, text="Operation Log", font=('Consolas', 14, 'bold')).pack(pady=10)
        text = tb.Text(popup, wrap=WORD)
        text.pack(fill=BOTH, expand=True, padx=10, pady=10)
        text.insert(END, "\n".join(self.log_data))
        text.config(state=DISABLED)

    # ----------------- UI Enhancements: hover & animation -----------------
    def _apply_button_hover_effect(self, widget):
        def on_enter(e):
            try:
                widget.configure(bootstyle="success")
            except:
                widget.config(relief='raised')
        def on_leave(e):
            try:
                widget.configure(bootstyle="warning-outline")
            except:
                widget.config(relief='flat')
        widget.bind("<Enter>", on_enter)
        widget.bind("<Leave>", on_leave)

    def _animate_background(self):
        # simple subtle animation: cycle background darkness to give 'alive' feeling
        colors = ["#0A0A0A", "#0E0E0E", "#080808", "#0C0C0C"]
        def loop(idx=0):
            try:
                self.configure(bg=colors[idx % len(colors)])
            except:
                pass
            self.after(400, lambda: loop(idx+1))
        loop()


if __name__ == "__main__":
    if getattr(sys, 'frozen', False):
        try:
            pyttsx3.init()
        except:
            print("Warning: Text-to-speech engine failed to initialize.")
    app = SteganographyApp()
    app.mainloop()
