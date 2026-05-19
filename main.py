import os
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image, ImageTk

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

# --- Colourful UI palette ---
# Background / accent colours used across the layout.
COLOR_TOP_BAR = "#1a1140"          # deep indigo top bar
COLOR_SIDEBAR = "#141b3b"          # deep navy sidebar
COLOR_IMAGE_FRAME = "#1f2937"      # slate image frame
COLOR_IMAGE_BORDER = "#a855f7"     # vibrant purple border
COLOR_ACCENT_TITLE = "#22d3ee"     # cyan accent for titles
COLOR_PROGRESS = "#fbbf24"         # amber for progress counter
COLOR_FOLDER_INFO = "#fcd34d"      # warm amber for folder name

# Action button colours: (fg_color, hover_color)
BTN_OPEN = ("#06b6d4", "#0891b2")   # cyan
BTN_UNDO = ("#f97316", "#c2410c")   # orange
BTN_PREV = ("#8b5cf6", "#6d28d9")   # violet
BTN_NEXT = ("#ec4899", "#be185d")   # pink
BTN_ADD  = ("#22c55e", "#15803d")   # green

# Category buttons cycle through this palette in order so the sidebar
# stays colourful no matter how many categories are added.
CATEGORY_COLORS = [
    ("#ef4444", "#b91c1c"),   # red
    ("#f97316", "#c2410c"),   # orange
    ("#eab308", "#a16207"),   # yellow
    ("#22c55e", "#15803d"),   # green
    ("#14b8a6", "#0f766e"),   # teal
    ("#06b6d4", "#0891b2"),   # cyan
    ("#3b82f6", "#1d4ed8"),   # blue
    ("#8b5cf6", "#6d28d9"),   # violet
    ("#ec4899", "#be185d"),   # pink
    ("#f43f5e", "#9f1239"),   # rose
]


class CategoryDialog(ctk.CTkToplevel):
    def __init__(self, parent, callback):
        super().__init__(parent)
        self.title("Add Category")
        self.geometry("350x250")
        self.callback = callback
        self.transient(parent)
        self.grab_set()

        self.label = ctk.CTkLabel(self, text="Category Name (Folder Name):",
                                  font=ctk.CTkFont(weight="bold"),
                                  text_color=COLOR_ACCENT_TITLE)
        self.label.pack(pady=(20, 5))
        self.entry = ctk.CTkEntry(self, width=250,
                                  border_color=COLOR_IMAGE_BORDER,
                                  border_width=2)
        self.entry.pack(pady=5)
        self.entry.focus()

        self.key_label = ctk.CTkLabel(self, text="Shortcut Key (Optional, e.g., '1', 'a'):",
                                      text_color=COLOR_FOLDER_INFO)
        self.key_label.pack(pady=(15, 5))
        self.key_entry = ctk.CTkEntry(self, width=60,
                                      border_color=COLOR_IMAGE_BORDER,
                                      border_width=2)
        self.key_entry.pack(pady=5)

        self.btn = ctk.CTkButton(self, text="Add Category", command=self.on_add,
                                 fg_color=BTN_ADD[0], hover_color=BTN_ADD[1],
                                 font=ctk.CTkFont(weight="bold"))
        self.btn.pack(pady=20)
        
        self.bind("<Return>", lambda e: self.on_add())
        self.bind("<Escape>", lambda e: self.destroy())

    def on_add(self):
        cat_name = self.entry.get().strip()
        key = self.key_entry.get().strip().lower()
        if cat_name:
            self.callback(cat_name, key)
            self.destroy()

class PhotoSorterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Desktop Photo Sorter")
        self.geometry("1000x700")
        self.minsize(800, 600)

        # State Variables
        self.source_folder = ""
        self.images = []       # list of absolute paths remaining to be sorted
        self.current_index = 0
        self.categories = {}   # name -> dict {'folder': path, 'key': shortcut}
        self.history = []      # list of dicts: {'original_path': path, 'new_path': path}
        self.category_color_index = 0  # rotates through CATEGORY_COLORS
        
        self.current_image_obj = None # To hold reference to prevent garbage collection

        self.setup_ui()
        
        # Keyboard bindings for navigation and undo
        self.bind("<Left>", lambda e: self.prev_image())
        self.bind("<Right>", lambda e: self.next_image())
        self.bind("<Control-z>", lambda e: self.undo_last_move())

    def setup_ui(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # --- Top Menu Frame ---
        self.top_frame = ctk.CTkFrame(self, height=60, corner_radius=0,
                                      fg_color=COLOR_TOP_BAR)
        self.top_frame.grid(row=0, column=0, columnspan=3, sticky="ew")

        self.btn_open_folder = ctk.CTkButton(self.top_frame, text="📁 Open Source Folder",
                                             command=self.open_source_folder,
                                             font=ctk.CTkFont(weight="bold"),
                                             fg_color=BTN_OPEN[0], hover_color=BTN_OPEN[1])
        self.btn_open_folder.pack(side="left", padx=15, pady=15)

        self.lbl_folder_info = ctk.CTkLabel(self.top_frame, text="No folder selected",
                                            text_color="#94a3b8")
        self.lbl_folder_info.pack(side="left", padx=15, pady=15)

        self.btn_undo = ctk.CTkButton(self.top_frame, text="↩ Undo Last (Ctrl+Z)",
                                      command=self.undo_last_move,
                                      fg_color=BTN_UNDO[0], hover_color=BTN_UNDO[1],
                                      font=ctk.CTkFont(weight="bold"))
        self.btn_undo.pack(side="right", padx=15, pady=15)

        self.lbl_progress = ctk.CTkLabel(self.top_frame, text="0 / 0",
                                         font=ctk.CTkFont(size=18, weight="bold"),
                                         text_color=COLOR_PROGRESS)
        self.lbl_progress.pack(side="right", padx=20, pady=15)

        # --- Left Sidebar (Categories) ---
        self.sidebar_frame = ctk.CTkScrollableFrame(self, width=280, corner_radius=0,
                                                    fg_color=COLOR_SIDEBAR)
        self.sidebar_frame.grid(row=1, column=0, sticky="nswe")

        self.lbl_cat_title = ctk.CTkLabel(self.sidebar_frame, text="🎨 Categories",
                                          font=ctk.CTkFont(size=20, weight="bold"),
                                          text_color=COLOR_ACCENT_TITLE)
        self.lbl_cat_title.pack(pady=(20, 10))

        self.btn_add_cat = ctk.CTkButton(self.sidebar_frame, text="+ Add Category",
                                         command=self.add_category_dialog,
                                         fg_color=BTN_ADD[0], hover_color=BTN_ADD[1],
                                         font=ctk.CTkFont(weight="bold"))
        self.btn_add_cat.pack(pady=10, fill="x", padx=20)

        self.category_buttons_frame = ctk.CTkFrame(self.sidebar_frame, fg_color="transparent")
        self.category_buttons_frame.pack(fill="both", expand=True, pady=10)

        # --- Main Image View ---
        self.image_frame = ctk.CTkFrame(self, corner_radius=12,
                                        fg_color=COLOR_IMAGE_FRAME,
                                        border_color=COLOR_IMAGE_BORDER,
                                        border_width=3)
        self.image_frame.grid(row=1, column=1, sticky="nswe", padx=15, pady=15)
        self.image_frame.pack_propagate(False)

        self.lbl_image = ctk.CTkLabel(self.image_frame,
                                      text="Open a folder to start sorting\n\nUse Left/Right arrows to skip photos",
                                      font=ctk.CTkFont(size=20),
                                      text_color="#cbd5e1")
        self.lbl_image.pack(expand=True, fill="both")

        # --- Bottom Controls ---
        self.bottom_controls = ctk.CTkFrame(self, height=60, fg_color="transparent")
        self.bottom_controls.grid(row=2, column=1, pady=(0, 15))

        self.btn_prev = ctk.CTkButton(self.bottom_controls, text="◀ Previous",
                                      command=self.prev_image, width=120,
                                      fg_color=BTN_PREV[0], hover_color=BTN_PREV[1],
                                      font=ctk.CTkFont(weight="bold"))
        self.btn_prev.pack(side="left", padx=10)

        self.btn_next = ctk.CTkButton(self.bottom_controls, text="Next ▶",
                                      command=self.next_image, width=120,
                                      fg_color=BTN_NEXT[0], hover_color=BTN_NEXT[1],
                                      font=ctk.CTkFont(weight="bold"))
        self.btn_next.pack(side="left", padx=10)

        # Handle window resizing smoothly
        self.bind("<Configure>", self.on_resize)
        self._after_id = None

    def open_source_folder(self):
        folder = filedialog.askdirectory(title="Select Source Folder")
        if folder:
            self.source_folder = folder
            self.lbl_folder_info.configure(text=f"Folder: {os.path.basename(folder)}",
                                           text_color=COLOR_FOLDER_INFO)
            self.load_images_from_folder()

    def load_images_from_folder(self):
        valid_extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tiff"}
        self.images = []
        try:
            for file in os.listdir(self.source_folder):
                ext = os.path.splitext(file)[1].lower()
                if ext in valid_extensions:
                    self.images.append(os.path.join(self.source_folder, file))
        except Exception as e:
            messagebox.showerror("Error", f"Could not read directory:\n{e}")
            return
            
        if self.images:
            self.current_index = 0
            self.show_current_image()
        else:
            self.lbl_image.configure(image=None, text="No images found in the selected folder.")
            self.lbl_progress.configure(text="0 / 0")

    def show_current_image(self):
        if not self.images:
            self.lbl_image.configure(image=None, text="🎉 All Done! Folder is empty.")
            self.lbl_progress.configure(text="0 / 0")
            self.update_idletasks() # Refresh UI
            return

        if self.current_index >= len(self.images):
            self.current_index = len(self.images) - 1
        elif self.current_index < 0:
            self.current_index = 0

        total = len(self.images)
        self.lbl_progress.configure(text=f"{self.current_index + 1} / {total}")
        
        image_path = self.images[self.current_index]
        self.display_image(image_path)

    def display_image(self, path):
        try:
            pil_img = Image.open(path)
            
            # calculate available size
            self.update_idletasks()
            frame_width = self.image_frame.winfo_width()
            frame_height = self.image_frame.winfo_height()
            
            # Fallback if window is not fully rendered yet
            if frame_width < 100: frame_width = 800
            if frame_height < 100: frame_height = 500

            # Calculate aspect ratio to fit within frame
            img_w, img_h = pil_img.size
            ratio = min(frame_width/img_w, frame_height/img_h)
            new_size = (int(img_w * ratio), int(img_h * ratio))

            pil_img = pil_img.resize(new_size, Image.LANCZOS)
            self.current_image_obj = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=new_size)
            
            self.lbl_image.configure(image=self.current_image_obj, text="")
        except Exception as e:
            self.lbl_image.configure(image=None, text=f"Error loading image:\n{os.path.basename(path)}")
            print(f"Error loading {path}: {e}")

    def on_resize(self, event):
        if event.widget == self:
            if self._after_id is not None:
                self.after_cancel(self._after_id)
            self._after_id = self.after(200, self.refresh_image_display)

    def refresh_image_display(self):
        if self.images and 0 <= self.current_index < len(self.images):
            self.display_image(self.images[self.current_index])

    def next_image(self):
        if self.images and self.current_index < len(self.images) - 1:
            self.current_index += 1
            self.show_current_image()

    def prev_image(self):
        if self.images and self.current_index > 0:
            self.current_index -= 1
            self.show_current_image()

    def add_category_dialog(self):
        if not self.source_folder:
            messagebox.showwarning("Warning", "Please open a source folder first.")
            return
        CategoryDialog(self, self._process_new_category)

    def _process_new_category(self, name, key):
        if name in self.categories:
            messagebox.showwarning("Warning", f"Category '{name}' already exists.")
            return

        folder_path = os.path.join(self.source_folder, name)
        if not os.path.exists(folder_path):
            try:
                os.makedirs(folder_path)
            except Exception as e:
                messagebox.showerror("Error", f"Could not create directory '{name}':\n{e}")
                return

        # Handle binding collisions or multiple bindings?
        # A simple approach is just assign it, if user duplicates a key it overwrites the binding for Tkinter.
        self.categories[name] = {'folder': folder_path, 'key': key}
        
        btn_text = name
        if key:
            btn_text += f"  [{key.upper()}]"
            # Bind the shortcut key
            self.bind(f"<Key-{key}>", lambda e, n=name: self.sort_current_to(n))

        fg, hover = CATEGORY_COLORS[self.category_color_index % len(CATEGORY_COLORS)]
        self.category_color_index += 1

        btn = ctk.CTkButton(self.category_buttons_frame, text=btn_text,
                            command=lambda n=name: self.sort_current_to(n),
                            height=45, font=ctk.CTkFont(size=14, weight="bold"),
                            fg_color=fg, hover_color=hover)
        btn.pack(pady=5, padx=15, fill="x")

    def sort_current_to(self, category_name):
        if not self.images or self.current_index >= len(self.images):
            return

        image_path = self.images[self.current_index]
        target_folder = self.categories[category_name]['folder']
        filename = os.path.basename(image_path)
        dest_path = os.path.join(target_folder, filename)

        # Handle file name conflicts
        base, ext = os.path.splitext(filename)
        counter = 1
        while os.path.exists(dest_path):
            dest_path = os.path.join(target_folder, f"{base}_{counter}{ext}")
            counter += 1

        try:
            shutil.move(image_path, dest_path)
            # Record action for undo
            self.history.append({
                'original_path': image_path,
                'new_path': dest_path,
                'index': self.current_index
            })
            
            # Remove from list
            self.images.pop(self.current_index)
            # show_current_image handles bounds internally
            self.show_current_image()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to move file:\n{e}")

    def undo_last_move(self):
        if not self.history:
            return
            
        last_action = self.history.pop()
        original = last_action['original_path']
        current = last_action['new_path']
        idx = last_action['index']

        try:
            shutil.move(current, original)
            # Put back in the list
            self.images.insert(idx, original)
            self.current_index = idx
            self.show_current_image()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to undo move. The file might have been moved or deleted manually.\n{e}")

if __name__ == "__main__":
    app = PhotoSorterApp()
    app.mainloop()
