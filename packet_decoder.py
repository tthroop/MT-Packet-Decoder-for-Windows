import os
import sys
import json
import shutil
import subprocess
import tempfile
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from send2trash import send2trash

APP_NAME = "MT Packet Decoder"

# -----------------------------------------------------------------------------
# PyInstaller resource path resolver
# -----------------------------------------------------------------------------
def resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)


# -----------------------------------------------------------------------------
# Silent subprocess execution flags (no flashing black window)
# -----------------------------------------------------------------------------
CREATE_NO_WINDOW = 0x08000000
startupinfo = subprocess.STARTUPINFO()
startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
startupinfo.wShowWindow = subprocess.SW_HIDE


# -----------------------------------------------------------------------------
# Config storage
# -----------------------------------------------------------------------------
CONFIG_DIR = os.path.join(os.getenv("APPDATA") or os.path.expanduser("~"), "PacketDecoder")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")


class PacketDecoderApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)

        # Fullscreen (resizable)
        w = self.root.winfo_screenwidth()
        h = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+0+0")

        # Window icon
        try:
            self.root.iconbitmap(resource_path("window.ico"))
        except:
            pass

        # Stored settings
        self.settings = {
            "decoder_location": "",
            "node_path": "",
            "last_decoder": "",
            "last_fport": "1",
        }

        self.logo_image = None

        # Load settings then set default decoder path if missing
        self.load_settings()
        self.auto_set_decoder_directory()
        self.save_settings()

        self.create_menu()
        self.create_main_label()

    # -------------------------------------------------------------------------
    # NEW DEFAULT: ~/My Packet Decoders
    # -------------------------------------------------------------------------
    def auto_set_decoder_directory(self):
        """
        If decoder_location is empty (first run), set default to:
        %USERPROFILE%\My Packet Decoders
        """
        if self.settings.get("decoder_location"):
            return  # User already set/changed the value

        home_dir = os.path.expanduser("~")
        default_dir = os.path.join(home_dir, "My Packet Decoders")

        try:
            os.makedirs(default_dir, exist_ok=True)
        except:
            pass

        self.settings["decoder_location"] = default_dir

    # -------------------------------------------------------------------------
    # Config
    # -------------------------------------------------------------------------
    def load_settings(self):
        if os.path.isfile(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    self.settings.update(json.load(f))
            except Exception as e:
                messagebox.showwarning(APP_NAME, f"Could not load config:\n{e}")

    def save_settings(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=2)
        except Exception as e:
            messagebox.showwarning(APP_NAME, f"Could not save config:\n{e}")

    # -------------------------------------------------------------------------
    # UI Setup
    # -------------------------------------------------------------------------
    def create_menu(self):
        menubar = tk.Menu(self.root)

        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        config_menu = tk.Menu(file_menu, tearoff=0)

        config_menu.add_command(label="Decoder Location", command=self.set_decoder_location)
        config_menu.add_command(label="Node.js Information", command=self.node_info)

        file_menu.add_cascade(label="Configuration", menu=config_menu)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)

        menubar.add_cascade(label="File", menu=file_menu)

        # Decoders menu
        dec_menu = tk.Menu(menubar, tearoff=0)
        dec_menu.add_command(label="List Decoders", command=self.list_decoders)
        dec_menu.add_command(label="Add Decoder", command=self.add_decoder)
        dec_menu.add_command(label="Remove Decoders", command=self.remove_decoders_window)
        menubar.add_cascade(label="Decoders", menu=dec_menu)

        # Process packet
        menubar.add_command(label="Process Packet", command=self.open_process_packet_window)

        self.root.config(menu=menubar)

    def create_main_label(self):
        frame = ttk.Frame(self.root)
        frame.pack(expand=True, pady=30)

        # Logo
        try:
            self.logo_image = tk.PhotoImage(file=resource_path("logo.png"))
            ttk.Label(frame, image=self.logo_image).pack(pady=(0, 20))
        except:
            pass

        ttk.Label(
            frame,
            text="MultiTech LoRaWAN Packet Decoder",
            font=("Segoe UI", 24, "bold"),
        ).pack(pady=(0, 15))

        instructions = (
            "1. Choose File → Configuration → Decoder Location to choose the directory of the "
            "sensor decoders you wish to use.\n\n"
            "2. Choose File → Configuration → Node.js Information to ensure node.js is installed. "
            "You can choose to install it from this location as well.\n\n"
            "3. Choose Decoders to list, add or remove decoders you would like to use.\n\n"
            "4. Choose Process Packet to paste a packet to be decoded. Choose the appropriate "
            "decoder and fPort for the packet."
        )

        ttk.Label(
            frame,
            text=instructions,
            font=("Segoe UI", 14),
            justify="left",
        ).pack(anchor="w", padx=20)

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    def apply_window_icon(self, win):
        try:
            win.iconbitmap(resource_path("window.ico"))
        except:
            pass

    def make_entry_paste(self, entry):
        menu = tk.Menu(entry, tearoff=0)
        menu.add_command(label="Paste", command=lambda: entry.event_generate("<<Paste>>"))
        entry.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def center(self, win):
        win.update_idletasks()
        w = win.winfo_width()
        h = win.winfo_height()
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        win.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    def show_output_dialog(self, title, text):
        win = tk.Toplevel(self.root)
        win.title(title)
        self.apply_window_icon(win)
        win.lift()
        win.focus_force()
        win.grab_set()

        txt = tk.Text(win, wrap="word", width=90, height=35)
        txt.pack(fill="both", expand=True, padx=10, pady=10)
        txt.insert("1.0", text)
        txt.config(state="disabled")

        ttk.Button(win, text="Close", command=win.destroy).pack(pady=10)
        self.center(win)

    # -------------------------------------------------------------------------
    # Decoder Directory Helpers
    # -------------------------------------------------------------------------
    def ensure_decoder_location(self):
        loc = self.settings.get("decoder_location")
        if not loc:
            messagebox.showwarning(APP_NAME, "Decoder Location is not set.")
            return False
        if not os.path.isdir(loc):
            messagebox.showwarning(APP_NAME, "Decoder Location does not exist.")
            return False
        return True

    def get_decoder_files(self):
        if not self.ensure_decoder_location():
            return []
        try:
            loc = self.settings["decoder_location"]
            return [
                os.path.join(loc, f)
                for f in os.listdir(loc)
                if f.lower().endswith(".js")
            ]
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Error reading decoder folder:\n{e}")
            return []

    # -------------------------------------------------------------------------
    # File > Configuration
    # -------------------------------------------------------------------------
    def set_decoder_location(self):
        d = filedialog.askdirectory()
        if d:
            self.settings["decoder_location"] = d
            self.save_settings()

    def find_node(self):
        search = [
            shutil.which("node"),
            r"C:\Program Files\nodejs\node.exe",
            r"C:\Program Files (x86)\nodejs\node.exe",
        ]
        for p in search:
            if p and os.path.isfile(p):
                return p
        return None

    def node_info(self):
        n = self.find_node()
        if n:
            self.settings["node_path"] = n
            self.save_settings()
            messagebox.showinfo(APP_NAME, f"Node.js found at:\n{n}")
        else:
            if messagebox.askyesno(APP_NAME, "Node.js not found. Open download page?"):
                webbrowser.open("https://nodejs.org/en/download")

    # -------------------------------------------------------------------------
    # Decoders menu
    # -------------------------------------------------------------------------
    def list_decoders(self):
        files = self.get_decoder_files()
        if not files:
            messagebox.showinfo(APP_NAME, "No decoder files found.")
            return
        messagebox.showinfo(APP_NAME, "\n".join(os.path.basename(f) for f in files))

    def add_decoder(self):
        if not self.ensure_decoder_location():
            return

        f = filedialog.askopenfilename(
            title="Select Decoder",
            filetypes=[("JavaScript Files", "*.js"), ("All files", "*.*")]
        )
        if not f:
            return

        dest = os.path.join(self.settings["decoder_location"], os.path.basename(f))
        if os.path.exists(dest):
            if not messagebox.askyesno(APP_NAME, "File exists. Overwrite?"):
                return

        shutil.copy2(f, dest)
        messagebox.showinfo(APP_NAME, "Decoder added.")

    def remove_decoders_window(self):
        files = self.get_decoder_files()
        if not files:
            return

        win = tk.Toplevel(self.root)
        win.title("Remove Decoders")
        self.apply_window_icon(win)
        win.grab_set()

        lb = tk.Listbox(win, selectmode=tk.MULTIPLE)
        lb.pack(fill="both", expand=True, padx=10, pady=10)
        for f in files:
            lb.insert(tk.END, os.path.basename(f))

        def delete():
            for i in lb.curselection():
                send2trash(files[i])
            win.destroy()

        ttk.Button(win, text="Delete", command=delete).pack()
        ttk.Button(win, text="Cancel", command=win.destroy).pack()

        self.center(win)

    # -------------------------------------------------------------------------
    # Process Packet
    # -------------------------------------------------------------------------
    def open_process_packet_window(self):
        files = self.get_decoder_files()
        if not files:
            return

        decoder_names = [os.path.basename(f) for f in files]

        win = tk.Toplevel(self.root)
        win.title("Decode Packet")
        self.apply_window_icon(win)
        win.grab_set()

        frm = ttk.Frame(win, padding=12)
        frm.pack(fill="both", expand=True)

        # DECODER
        ttk.Label(frm, text="Decoder").grid(row=0, column=0, sticky="w")
        last_dec = self.settings.get("last_decoder", decoder_names[0])
        if last_dec not in decoder_names:
            last_dec = decoder_names[0]

        decoder_var = tk.StringVar(value=last_dec)
        decoder_dd = ttk.Combobox(frm, values=decoder_names, textvariable=decoder_var, state="readonly", width=40)
        decoder_dd.grid(row=1, column=0, sticky="w")

        # PACKET
        ttk.Label(frm, text="Packet (base64)").grid(row=0, column=1, sticky="w")
        packet_var = tk.StringVar()
        packet_entry = ttk.Entry(frm, textvariable=packet_var, width=50)
        packet_entry.grid(row=1, column=1, sticky="w")
        self.make_entry_paste(packet_entry)

        # fPort
        ttk.Label(frm, text="fPort").grid(row=0, column=2, sticky="w")
        fport_var = tk.StringVar(value=self.settings.get("last_fport", "1"))
        fport_entry = ttk.Entry(frm, textvariable=fport_var, width=6)
        fport_entry.grid(row=1, column=2, sticky="w")

        # Reset fPort to 1 when choosing a different decoder
        def reset_fport(_):
            fport_var.set("1")
        decoder_dd.bind("<<ComboboxSelected>>", reset_fport)

        # Save UI selections
        def save_local_settings():
            self.settings["last_decoder"] = decoder_var.get()
            val = fport_var.get().strip()
            self.settings["last_fport"] = val if val.isdigit() and int(val) >= 1 else "1"
            self.save_settings()

        def cancel():
            save_local_settings()
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", cancel)

        # ---------------------------------------------------------------------
        # DECODE LOGIC (Wrapper JS included and functional)
        # ---------------------------------------------------------------------
        def decode():
            node = self.settings.get("node_path") or self.find_node()
            if not node:
                messagebox.showerror(APP_NAME, "Node.js not found.")
                return

            decoder_path = files[decoder_names.index(decoder_var.get())]

            with open(decoder_path, "r", encoding="utf-8") as f:
                decoder_js = f.read()

            wrapper_js = """
if (typeof decodeUplink !== "function") {
  console.error("decodeUplink function not found in decoder.");
  process.exit(1);
}

if (require.main === module) {
  const base64 = process.argv[2];
  const fPort = parseInt(process.argv[3], 10) || 1;

  let bytes;
  try {
    bytes = Array.from(Buffer.from(base64, "base64"));
  } catch (e) {
    console.error("Base64 decode error:", e.message);
    process.exit(1);
  }

  try {
    const result = decodeUplink({ bytes, fPort });
    console.log(JSON.stringify(result, null, 2));
  } catch (e) {
    console.error("Decode error:", e.message);
    process.exit(1);
  }
}
"""

            # Create temp JS file
            with tempfile.NamedTemporaryFile(delete=False, suffix=".js") as tmp:
                tmp.write((decoder_js + "\n\n" + wrapper_js).encode("utf-8"))
                temp_js_path = tmp.name

            cmd = [
                node,
                temp_js_path,
                packet_var.get().strip(),
                fport_var.get().strip(),
            ]

            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=10,
                    creationflags=CREATE_NO_WINDOW,
                    startupinfo=startupinfo,
                )
            finally:
                try:
                    os.remove(temp_js_path)
                except:
                    pass

            save_local_settings()

            stdout = result.stdout.strip()
            stderr = result.stderr.strip()

            if stdout and stderr:
                text = stdout + "\n\nSTDERR:\n" + stderr
            elif stdout:
                text = stdout
            elif stderr:
                text = "STDERR:\n" + stderr
            else:
                text = "Decoder returned no output."

            self.show_output_dialog("Decode Result", text)

        # Buttons
        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=2, column=0, columnspan=3, sticky="e", pady=20)

        ttk.Button(btn_frame, text="Decode", command=decode).pack(side=tk.RIGHT, padx=10)
        ttk.Button(btn_frame, text="Cancel", command=cancel).pack(side=tk.RIGHT)

        self.center(win)


def main():
    root = tk.Tk()
    PacketDecoderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
