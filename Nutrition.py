import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from PIL import Image, ImageTk
import json
import os
import re
from datetime import date, datetime, timedelta
try:
    import google.generativeai as genai
except ImportError:
    genai = None
# CONFIG 
USER_DB = "users.json"
DATA_DB = "nutrition_data.json"
CONFIG_FILE = "config.json"
model = None
def load_api_key():
    """Checks the environment variable first, then a local config file."""
    key = os.environ.get("GOOGLE_API_KEY", "")
    if key:
        return key
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f).get("api_key", "")
        except Exception:
            return ""
    return ""
def save_api_key(key):
    with open(CONFIG_FILE, "w") as f:
        json.dump({"api_key": key}, f)
def init_model():
    """(Re)initializes the Gemini model using whatever key is currently available."""
    global model
    key = load_api_key()
    if genai and key:
        try:
            genai.configure(api_key=key)
            model = genai.GenerativeModel("gemini-flash-latest")
            return True
        except Exception:
            model = None
            return False
    model = None
    return False
init_model()
COLORS = {
    "bg": "#0B0F14",
    "panel": "#131A22",
    "card": "#1B2430",
    "card_hi": "#283548",
    "accent": "#14B8A6",     
    "accent_dk": "#0F766E",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "danger": "#EF4444",
    "warning": "#F59E0B",
    "protein": "#14B8A6",
    "carbs": "#FBBF24",
    "fats": "#FB7185",
}
F_TITLE = ("Segoe UI", 24, "bold")
F_H1 = ("Segoe UI", 18, "bold")
F_H2 = ("Segoe UI", 13, "bold")
F_BODY = ("Segoe UI", 11)
F_SMALL = ("Segoe UI", 9)
F_BTN = ("Segoe UI", 11, "bold")

WATER_TARGET = 8 

GOAL_ADJUST = {"Lose Weight": -500, "Maintain": 0, "Gain Muscle": 300}
# STORAGE HELPERS 
def ensure_db():
    if not os.path.exists(USER_DB):
        with open(USER_DB, "w") as f:
            json.dump({"admin": "1234"}, f)
    if not os.path.exists(DATA_DB):
        with open(DATA_DB, "w") as f:
            json.dump({}, f)
def load_json(path):
    with open(path, "r") as f:
        return json.load(f)
def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
def default_profile():
    return {
        "age": "25",
        "weight": "70",
        "height": "175",
        "gender": "Male",
        "goal": "Maintain",
        "target_calories": 2200,
    }
def get_user_data(username):
    data = load_json(DATA_DB)
    if username not in data:
        data[username] = {"profile": default_profile(), "meals": [], "water": {}}
        save_json(DATA_DB, data)
    udata = data[username]
    udata.setdefault("profile", default_profile())
    udata.setdefault("meals", [])
    udata.setdefault("water", {})
    return udata
def save_user_data(username, udata):
    data = load_json(DATA_DB)
    data[username] = udata
    save_json(DATA_DB, data)
# AI ANALYSIS 
def analyze_image_with_gemini(image_path):
    """Sends the image to Gemini and asks for strict JSON nutrition data."""
    if model is None:
        return {"error": "No API key configured. Set the GOOGLE_API_KEY environment variable and restart."}
    try:
        img = Image.open(image_path)
        prompt = (
            "You are a professional nutritionist analyzing a food photo.\n"
            "Identify each visible food item and estimate its portion and nutrition.\n"
            "Respond with STRICT JSON ONLY — no markdown fences, no commentary — in exactly this shape:\n"
            "{\n"
            '  "items": [{"name": "string", "portion": "string", "calories": number}],\n'
            '  "totals": {"calories": number, "protein_g": number, "carbs_g": number, "fats_g": number},\n'
            '  "health_tip": "string"\n'
            "}"
        )
        response = model.generate_content([prompt, img])
        text = response.text.strip()
        text = re.sub(r"^```(json)?|```$", "", text, flags=re.MULTILINE).strip()
        parsed = json.loads(text)
        return parsed
    except json.JSONDecodeError:
        return {"error": "Couldn't read the AI's response. Try a clearer photo and try again."}
    except Exception as e:
        return {"error": str(e)}
# SCROLLABLE FRAME
class ScrollableFrame(tk.Frame):
    """A vertically scrollable frame with mouse-wheel support."""
    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0)
        vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.body = tk.Frame(self.canvas, bg=bg)
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.window_id = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self.window_id, width=e.width))
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)
    def _bind_wheel(self, _e=None):
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Button-4>", self._on_wheel)
        self.canvas.bind_all("<Button-5>", self._on_wheel)
    def _unbind_wheel(self, _e=None):
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")
    def _on_wheel(self, event):
        if getattr(event, "num", None) == 4:
            self.canvas.yview_scroll(-2, "units")
        elif getattr(event, "num", None) == 5:
            self.canvas.yview_scroll(2, "units")
        else:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
# MAIN APP 
class NutritionApp:
    def __init__(self, root):
        self.root = root
        self.root.title("NutritionAI — Smart Food Scanner")
        self.root.geometry("1280x1000")
        self.root.minsize(1024, 680)
        self.root.configure(bg=COLORS["bg"])
        self.username = None
        self.udata = None
        self.current_image_path = None
        self.active_tab = "scanner"
        self._setup_ttk_style()
        self.container = tk.Frame(self.root, bg=COLORS["bg"])
        self.container.pack(side="top", fill="both", expand=True)
        self.show_login_page()
    def _setup_ttk_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TScrollbar", background=COLORS["card"], troughcolor=COLORS["panel"],
                         bordercolor=COLORS["panel"], arrowcolor=COLORS["text"])

    def clear_screen(self):
        for widget in self.container.winfo_children():
            widget.destroy()
    
    # PAGE 1 — LOGIN / REGISTER
    def show_login_page(self):
        self.clear_screen()
        ensure_db()
        self.username = None
        frame = tk.Frame(self.container, bg=COLORS["bg"])
        frame.pack(fill="both", expand=True)
        box = tk.Frame(frame, bg=COLORS["panel"], padx=55, pady=50)
        box.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(box, text="🤖", font=("Segoe UI", 36), bg=COLORS["panel"]).pack()
        tk.Label(box, text="NutritionAI", font=F_TITLE, fg=COLORS["accent"], bg=COLORS["panel"]).pack(pady=(0, 4))
        tk.Label(box, text="Scan your meals.", font=F_SMALL,
                 fg=COLORS["muted"], bg=COLORS["panel"]).pack(pady=(0, 25))

        tk.Label(box, text="Username", fg=COLORS["muted"], bg=COLORS["panel"], font=F_SMALL).pack(anchor="w")
        self.u_ent = tk.Entry(box, font=F_BODY, bd=0, bg=COLORS["card"], fg=COLORS["text"],
                               insertbackground=COLORS["text"], relief="flat")
        self.u_ent.pack(fill="x", pady=(5, 15), ipady=7)

        tk.Label(box, text="Password", fg=COLORS["muted"], bg=COLORS["panel"], font=F_SMALL).pack(anchor="w")
        pw_row = tk.Frame(box, bg=COLORS["card"])
        pw_row.pack(fill="x", pady=(5, 6))
        self.p_ent = tk.Entry(pw_row, font=F_BODY, bd=0, show="*", bg=COLORS["card"], fg=COLORS["text"],
                               insertbackground=COLORS["text"], relief="flat")
        self.p_ent.pack(side="left", fill="x", expand=True, ipady=7, padx=(8, 0))
        self._pw_visible = False
        self.pw_toggle_btn = tk.Button(pw_row, text="👁", bd=0, bg=COLORS["card"], fg=COLORS["muted"],
                                        activebackground=COLORS["card"], command=self._toggle_pw)
        self.pw_toggle_btn.pack(side="right", padx=4)

        self.login_status = tk.Label(box, text="", fg=COLORS["danger"], bg=COLORS["panel"], font=F_SMALL)
        self.login_status.pack(anchor="w", pady=(0, 10))

        btn_frame = tk.Frame(box, bg=COLORS["panel"])
        btn_frame.pack(fill="x", pady=(5, 0))

        tk.Button(btn_frame, text="Login", bg=COLORS["accent"], fg="#0f0f1a", font=F_BTN, bd=0,
                  width=13, pady=9, activebackground=COLORS["accent_dk"],
                  command=self.handle_login).pack(side="left")
        tk.Button(btn_frame, text="Register", bg=COLORS["card"], fg=COLORS["text"], font=F_BTN, bd=0,
                  width=13, pady=9, activebackground=COLORS["card_hi"],
                  command=self.handle_register).pack(side="right")

        self.root.bind("<Return>", lambda e: self.handle_login())

    def _toggle_pw(self):
        self._pw_visible = not self._pw_visible
        self.p_ent.config(show="" if self._pw_visible else "*")
        self.pw_toggle_btn.config(fg=COLORS["accent"] if self._pw_visible else COLORS["muted"])

    def handle_login(self):
        u, p = self.u_ent.get().strip(), self.p_ent.get().strip()
        if not u or not p:
            self.login_status.config(text="Enter a username and password.")
            return
        users = load_json(USER_DB)
        if u in users and users[u] == p:
            self.root.unbind("<Return>")
            self.username = u
            self.udata = get_user_data(u)
            self.show_dashboard()
        else:
            self.login_status.config(text="Invalid username or password.")

    def handle_register(self):
        u, p = self.u_ent.get().strip(), self.p_ent.get().strip()
        if not u or not p:
            self.login_status.config(text="Enter a username and password.")
            return
        users = load_json(USER_DB)
        if u in users:
            self.login_status.config(text="That username is already taken.")
            return
        users[u] = p
        save_json(USER_DB, users)
        get_user_data(u)  # initialize their data record
        self.login_status.config(fg=COLORS["accent"], text="Account created! You can log in now.")
    # PAGE 2 — DASHBOARD (sidebar + tab content)
    def show_dashboard(self):
        self.clear_screen()
        self.current_image_path = None
        self.last_result = None
        #  SIDEBAR 
        sidebar_container = ScrollableFrame(self.container, COLORS["panel"])
        sidebar_container.pack(side="left", fill="y")

        self.sidebar = sidebar_container.body
        self.sidebar.configure(bg=COLORS["panel"])

        header = tk.Frame(self.sidebar, bg=COLORS["panel"])
        header.pack(fill="x", pady=(25, 15), padx=25)
        top_line = tk.Frame(header, bg=COLORS["panel"])
        top_line.pack(fill="x")
        tk.Label(top_line, text="🤖 NutritionAI", font=F_H1, fg=COLORS["accent"], bg=COLORS["panel"]).pack(side="left")
        tk.Button(top_line, text="⚙", font=F_BODY, bd=0, bg=COLORS["panel"], fg=COLORS["muted"],
                  activebackground=COLORS["panel"], activeforeground=COLORS["accent"],
                  command=self.open_api_key_dialog).pack(side="right")
        tk.Label(header, text=f"Hi, {self.username} 👋", font=F_SMALL, fg=COLORS["muted"],
                 bg=COLORS["panel"]).pack(anchor="w", pady=(2, 0))
        if model is None:
            tk.Label(header, text="⚠ No API key set — click ⚙", font=F_SMALL, fg=COLORS["warning"],
                     bg=COLORS["panel"]).pack(anchor="w", pady=(4, 0))

        # Nav buttons
        nav = tk.Frame(self.sidebar, bg=COLORS["panel"])
        nav.pack(fill="x", padx=20, pady=(5, 15))
        self.nav_buttons = {}
        for key, label in [("scanner", "📷  Scanner"), ("history", "📜  History"), ("trends", "📈  Trends")]:
            b = tk.Button(nav, text=label, font=F_BODY, bd=0, anchor="w", padx=15, pady=8,
                          command=lambda k=key: self.switch_tab(k))
            b.pack(fill="x", pady=3)
            self.nav_buttons[key] = b

        ttk.Separator(self.sidebar, orient="horizontal").pack(fill="x", padx=20, pady=10)

        # Profile fields
        tk.Label(self.sidebar, text="📊 Profile", font=F_H2, fg=COLORS["text"], bg=COLORS["panel"]).pack(
            padx=25, anchor="w")

        prof = self.udata["profile"]
        self.age_var = self._sidebar_field("Age", prof.get("age", "25"))
        self.weight_var = self._sidebar_field("Weight (kg)", prof.get("weight", "70"))
        self.height_var = self._sidebar_field("Height (cm)", prof.get("height", "175"))

        tk.Label(self.sidebar, text="Gender", fg=COLORS["muted"], bg=COLORS["panel"], font=F_SMALL).pack(
            padx=25, anchor="w", pady=(8, 0))
        self.gender_var = tk.StringVar(value=prof.get("gender", "Male"))
        ttk.OptionMenu(self.sidebar, self.gender_var, self.gender_var.get(), "Male", "Female").pack(
            padx=25, pady=4, fill="x")

        tk.Label(self.sidebar, text="Goal", fg=COLORS["muted"], bg=COLORS["panel"], font=F_SMALL).pack(
            padx=25, anchor="w", pady=(8, 0))
        self.goal_var = tk.StringVar(value=prof.get("goal", "Maintain"))
        ttk.OptionMenu(self.sidebar, self.goal_var, self.goal_var.get(),
                       "Lose Weight", "Maintain", "Gain Muscle").pack(padx=25, pady=4, fill="x")

        tk.Button(self.sidebar, text="Save Profile", bg=COLORS["card"], fg=COLORS["text"], bd=0, font=F_BODY,
                  activebackground=COLORS["card_hi"], command=self.save_profile).pack(
            pady=(10, 5), padx=25, fill="x", ipady=6)

        self.target_label = tk.Label(self.sidebar, text=f"Target: {prof.get('target_calories', 2200)} kcal/day",
                                      font=F_H2, fg=COLORS["accent"], bg=COLORS["panel"])
        self.target_label.pack(pady=(2, 2))
        self.bmi_label = tk.Label(self.sidebar, text="", font=F_SMALL, fg=COLORS["muted"], bg=COLORS["panel"])
        self.bmi_label.pack(pady=(0, 10))
        self._refresh_bmi()

        ttk.Separator(self.sidebar, orient="horizontal").pack(fill="x", padx=20, pady=10)

        # Water tracker
        tk.Label(self.sidebar, text="💧 Water Intake", font=F_H2, fg=COLORS["text"], bg=COLORS["panel"]).pack(
            padx=25, anchor="w")
        water_row = tk.Frame(self.sidebar, bg=COLORS["panel"])
        water_row.pack(pady=8)
        tk.Button(water_row, text="−", font=F_BTN, bd=0, width=3, bg=COLORS["card"], fg=COLORS["text"],
                  command=lambda: self.adjust_water(-1)).pack(side="left", padx=6)
        self.water_label = tk.Label(water_row, text="", font=F_H2, fg=COLORS["accent"], bg=COLORS["panel"], width=8)
        self.water_label.pack(side="left")
        tk.Button(water_row, text="+", font=F_BTN, bd=0, width=3, bg=COLORS["card"], fg=COLORS["text"],
                  command=lambda: self.adjust_water(1)).pack(side="left", padx=6)
        self._refresh_water_label()

        tk.Button(self.sidebar, text="LOGOUT", bg=COLORS["danger"], fg="white", bd=0, font=F_BTN,
                  activebackground="#cc4a56",
                  command=self.show_login_page).pack(side="bottom", fill="x", padx=25, pady=25)

        #  MAIN CONTENT 
        self.main = tk.Frame(self.container, bg=COLORS["bg"])
        self.main.pack(side="right", fill="both", expand=True)

        self.switch_tab("scanner")

    def _sidebar_field(self, label, default):
        tk.Label(self.sidebar, text=label, fg=COLORS["muted"], bg=COLORS["panel"], font=F_SMALL).pack(
            padx=25, anchor="w", pady=(8, 0))
        e = tk.Entry(self.sidebar, bg=COLORS["card"], fg=COLORS["text"], bd=0, font=F_BODY,
                     insertbackground=COLORS["text"])
        e.insert(0, default)
        e.pack(fill="x", padx=25, pady=4, ipady=7)
        return e

    def switch_tab(self, tab):
        self.active_tab = tab
        for key, btn in self.nav_buttons.items():
            if key == tab:
                btn.config(bg=COLORS["accent"], fg="#0f0f1a", activebackground=COLORS["accent_dk"])
            else:
                btn.config(bg=COLORS["panel"], fg=COLORS["muted"], activebackground=COLORS["card"])

        for widget in self.main.winfo_children():
            widget.destroy()

        if tab == "scanner":
            self.build_scanner_tab()
        elif tab == "history":
            self.build_history_tab()
        elif tab == "trends":
            self.build_trends_tab()

    #  Profile logic 
    def open_api_key_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("Set Gemini API Key")
        dlg.configure(bg=COLORS["panel"])
        dlg.geometry("440x230")
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(dlg, text="🔑 Gemini API Key", font=F_H1, fg=COLORS["accent"], bg=COLORS["panel"]).pack(
            pady=(20, 5))
        tk.Label(dlg, text="Get a free key at aistudio.google.com/apikey", font=F_SMALL,
                 fg=COLORS["muted"], bg=COLORS["panel"]).pack(pady=(0, 15))

        ent = tk.Entry(dlg, font=F_BODY, bd=0, bg=COLORS["card"], fg=COLORS["text"],
                       insertbackground=COLORS["text"], show="*")
        ent.insert(0, load_api_key())
        ent.pack(fill="x", padx=30, ipady=8)

        status = tk.Label(dlg, text="", font=F_SMALL, bg=COLORS["panel"], fg=COLORS["accent"])
        status.pack(pady=(10, 0))

        def do_save():
            key = ent.get().strip()
            if not key:
                status.config(fg=COLORS["danger"], text="Please enter a key.")
                return
            save_api_key(key)
            ok = init_model()
            if ok:
                status.config(fg=COLORS["accent"], text="Saved! AI scanning is now active.")
                dlg.after(900, dlg.destroy)
            else:
                status.config(fg=COLORS["danger"], text="Couldn't initialize with that key.")

        btn_row = tk.Frame(dlg, bg=COLORS["panel"])
        btn_row.pack(pady=20)
        tk.Button(btn_row, text="Save", font=F_BTN, bd=0, bg=COLORS["accent"], fg="#0f0f1a",
                  width=12, pady=8, command=do_save).pack(side="left", padx=8)
        tk.Button(btn_row, text="Cancel", font=F_BODY, bd=0, bg=COLORS["card"], fg=COLORS["text"],
                  width=12, pady=8, command=dlg.destroy).pack(side="left", padx=8)

    def save_profile(self):
        try:
            w = float(self.weight_var.get())
            h = float(self.height_var.get())
            a = float(self.age_var.get())
        except ValueError:
            messagebox.showerror("Error", "Age, weight and height must be numbers.")
            return

        gender = self.gender_var.get()
        goal = self.goal_var.get()
        bmr = (10 * w) + (6.25 * h) - (5 * a) + (5 if gender == "Male" else -161)
        target = int(bmr * 1.3) + GOAL_ADJUST.get(goal, 0)

        self.udata["profile"] = {
            "age": self.age_var.get(), "weight": self.weight_var.get(), "height": self.height_var.get(),
            "gender": gender, "goal": goal, "target_calories": target,
        }
        save_user_data(self.username, self.udata)

        self.target_label.config(text=f"Target: {target} kcal/day")
        self._refresh_bmi()
        if self.active_tab == "scanner":
            self.switch_tab("scanner")
        messagebox.showinfo("Saved", "Profile updated!")

    def _refresh_bmi(self):
        try:
            w = float(self.weight_var.get())
            h = float(self.height_var.get()) / 100
            bmi = w / (h * h)
            if bmi < 18.5:
                cat = "Underweight"
            elif bmi < 25:
                cat = "Normal"
            elif bmi < 30:
                cat = "Overweight"
            else:
                cat = "Obese"
            self.bmi_label.config(text=f"BMI: {bmi:.1f} ({cat})")
        except (ValueError, ZeroDivisionError):
            self.bmi_label.config(text="")

    #  Water logic 
    def _today(self):
        return date.today().isoformat()

    def adjust_water(self, delta):
        today = self._today()
        current = self.udata["water"].get(today, 0)
        current = max(0, current + delta)
        self.udata["water"][today] = current
        save_user_data(self.username, self.udata)
        self._refresh_water_label()

    def _refresh_water_label(self):
        today_count = self.udata["water"].get(self._today(), 0)
        self.water_label.config(text=f"{today_count}/{WATER_TARGET}")

    # TAB — SCANNER
    def build_scanner_tab(self):
        wrap = ScrollableFrame(self.main, COLORS["bg"])
        wrap.pack(fill="both", expand=True)
        body = wrap.body

        tk.Label(body, text="🍲 AI Food Scanner", font=F_TITLE, fg=COLORS["text"], bg=COLORS["bg"]).pack(
            anchor="w", padx=40, pady=(30, 5))
        tk.Label(body, text="Upload a photo of your meal and let AI estimate the nutrition.",
                 font=F_BODY, fg=COLORS["muted"], bg=COLORS["bg"]).pack(anchor="w", padx=40, pady=(0, 20))

        # Daily progress card
        card = tk.Frame(body, bg=COLORS["card"], padx=25, pady=20)
        card.pack(fill="x", padx=40, pady=(0, 20))
        today_cal = self._today_calories()
        target = self.udata["profile"].get("target_calories", 2200)
        tk.Label(card, text=f"🔥 Today's Calories: {today_cal} / {target} kcal", font=F_H2,
                 fg=COLORS["text"], bg=COLORS["card"]).pack(anchor="w")
        self.progress_canvas = tk.Canvas(card, height=18, bg=COLORS["panel"], highlightthickness=0)
        self.progress_canvas.pack(fill="x", pady=(10, 0))
        self.progress_canvas.bind("<Configure>", lambda e: self._draw_progress_bar(today_cal, target))

        # Upload + analyze row
        row = tk.Frame(body, bg=COLORS["bg"])
        row.pack(fill="x", padx=40, pady=(0, 10))
        tk.Button(row, text="📷  Upload Meal Photo", bg=COLORS["card"], fg=COLORS["text"], font=F_BODY,
                  bd=0, padx=25, pady=10, activebackground=COLORS["card_hi"],
                  command=self.upload_photo).pack(side="left")

        self.preview_label = tk.Label(row, bg=COLORS["bg"], text="No image selected", fg=COLORS["muted"],
                                       font=F_SMALL)
        self.preview_label.pack(side="left", padx=20)

        self.analyze_btn = tk.Button(body, text="✨  Analyze Calories & Nutrients", bg=COLORS["accent"],
                                      fg="#0f0f1a", font=F_BTN, bd=0, padx=30, pady=12,
                                      activebackground=COLORS["accent_dk"], command=self.run_analysis)
        self.analyze_btn.pack(padx=40, pady=(10, 25), anchor="w")

        self.results_holder = tk.Frame(body, bg=COLORS["bg"])
        self.results_holder.pack(fill="both", expand=True, padx=40, pady=(0, 30))

        if getattr(self, "last_result", None):
            self._render_results(self.last_result)
        else:
            tk.Label(self.results_holder, text="Your scan results will appear here.", font=F_BODY,
                     fg=COLORS["muted"], bg=COLORS["bg"]).pack(anchor="w", pady=20)

    def _today_calories(self):
        today = self._today()
        return int(sum(m["totals"].get("calories", 0) for m in self.udata["meals"] if m.get("date") == today))

    def _draw_progress_bar(self, current, target):
        c = self.progress_canvas
        c.delete("all")
        w = c.winfo_width() or 800
        h = 18
        pct = min(1.0, current / target) if target else 0
        c.create_rectangle(0, 0, w, h, fill=COLORS["panel"], width=0)
        color = COLORS["accent"] if pct < 0.85 else (COLORS["warning"] if pct <= 1.0 else COLORS["danger"])
        c.create_rectangle(0, 0, int(w * pct), h, fill=color, width=0)

    def upload_photo(self):
        file_path = filedialog.askopenfilename(filetypes=[("Images", "*.jpg *.jpeg *.png")])
        if file_path:
            self.current_image_path = file_path
            img = Image.open(file_path)
            img.thumbnail((90, 90))
            self.tk_img = ImageTk.PhotoImage(img)
            self.preview_label.config(image=self.tk_img, text="", compound="left")
            self.preview_label.config(text=f"  {os.path.basename(file_path)}")

    def run_analysis(self):
        if not self.current_image_path:
            messagebox.showwarning("Warning", "Please upload a photo first!")
            return

        self.analyze_btn.config(state="disabled", text="🔍 Scanning...")
        self.root.update()

        result = analyze_image_with_gemini(self.current_image_path)
        self.analyze_btn.config(state="normal", text="✨  Analyze Calories & Nutrients")

        if "error" in result:
            if "API key" in result["error"]:
                if messagebox.askyesno("API Key Needed", result["error"] + "\n\nSet it now?"):
                    self.open_api_key_dialog()
            else:
                messagebox.showerror("Scan Error", result["error"])
            return

        # Save to history
        entry = {
            "date": self._today(),
            "time": datetime.now().strftime("%H:%M"),
            "image_name": os.path.basename(self.current_image_path),
            "items": result.get("items", []),
            "totals": result.get("totals", {"calories": 0, "protein_g": 0, "carbs_g": 0, "fats_g": 0}),
            "health_tip": result.get("health_tip", ""),
        }
        self.udata["meals"].append(entry)
        save_user_data(self.username, self.udata)

        self.last_result = result
        self._render_results(result)

        today_cal = self._today_calories()
        target = self.udata["profile"].get("target_calories", 2200)
        self._draw_progress_bar(today_cal, target)

    def _render_results(self, result):
        for w in self.results_holder.winfo_children():
            w.destroy()

        totals = result.get("totals", {})
        items = result.get("items", [])
        tip = result.get("health_tip", "")

        # Totals chips
        chip_row = tk.Frame(self.results_holder, bg=COLORS["bg"])
        chip_row.pack(fill="x", pady=(0, 15))
        chips = [
            ("Calories", f"{totals.get('calories', 0):.0f} kcal", COLORS["accent"]),
            ("Protein", f"{totals.get('protein_g', 0):.0f} g", COLORS["protein"]),
            ("Carbs", f"{totals.get('carbs_g', 0):.0f} g", COLORS["carbs"]),
            ("Fats", f"{totals.get('fats_g', 0):.0f} g", COLORS["fats"]),
        ]
        for label, value, color in chips:
            chip = tk.Frame(chip_row, bg=COLORS["card"], padx=18, pady=12)
            chip.pack(side="left", padx=(0, 12), fill="y")
            tk.Label(chip, text=label, font=F_SMALL, fg=COLORS["muted"], bg=COLORS["card"]).pack(anchor="w")
            tk.Label(chip, text=value, font=F_H2, fg=color, bg=COLORS["card"]).pack(anchor="w")

        # Macro bars
        macro_card = tk.Frame(self.results_holder, bg=COLORS["card"], padx=20, pady=18)
        macro_card.pack(fill="x", pady=(0, 15))
        tk.Label(macro_card, text="Macro Breakdown", font=F_H2, fg=COLORS["text"], bg=COLORS["card"]).pack(
            anchor="w", pady=(0, 10))
        max_macro = max(totals.get("protein_g", 0), totals.get("carbs_g", 0), totals.get("fats_g", 0), 1)
        for label, val, color in [("Protein", totals.get("protein_g", 0), COLORS["protein"]),
                                   ("Carbs", totals.get("carbs_g", 0), COLORS["carbs"]),
                                   ("Fats", totals.get("fats_g", 0), COLORS["fats"])]:
            row = tk.Frame(macro_card, bg=COLORS["card"])
            row.pack(fill="x", pady=4)
            tk.Label(row, text=f"{label}", font=F_SMALL, fg=COLORS["muted"], bg=COLORS["card"], width=10,
                     anchor="w").pack(side="left")
            bar_bg = tk.Canvas(row, height=14, bg=COLORS["panel"], highlightthickness=0)
            bar_bg.pack(side="left", fill="x", expand=True, padx=8)
            bar_bg.update_idletasks()

            def draw(canvas=bar_bg, value=val, color=color):
                canvas.delete("all")
                w = canvas.winfo_width() or 400
                pct = value / max_macro
                canvas.create_rectangle(0, 0, w, 14, fill=COLORS["panel"], width=0)
                canvas.create_rectangle(0, 0, int(w * pct), 14, fill=color, width=0)
            bar_bg.bind("<Configure>", lambda e, d=draw: d())
            tk.Label(row, text=f"{val:.0f}g", font=F_SMALL, fg=COLORS["text"], bg=COLORS["card"], width=6).pack(
                side="left")
        # Items list
        if items:
            items_card = tk.Frame(self.results_holder, bg=COLORS["card"], padx=20, pady=15)
            items_card.pack(fill="x", pady=(0, 15))
            tk.Label(items_card, text="Detected Items", font=F_H2, fg=COLORS["text"], bg=COLORS["card"]).pack(
                anchor="w", pady=(0, 8))
            for it in items:
                line = f"• {it.get('name', '?')} — {it.get('portion', '')} ({it.get('calories', 0):.0f} kcal)"
                tk.Label(items_card, text=line, font=F_BODY, fg=COLORS["text"], bg=COLORS["card"],
                         anchor="w", justify="left", wraplength=700).pack(fill="x", pady=2)
        # Health tip
        if tip:
            tip_card = tk.Frame(self.results_holder, bg=COLORS["card"], padx=20, pady=15)
            tip_card.pack(fill="x")
            tk.Label(tip_card, text="💡 Health Tip", font=F_H2, fg=COLORS["accent"], bg=COLORS["card"]).pack(
                anchor="w", pady=(0, 6))
            tk.Label(tip_card, text=tip, font=F_BODY, fg=COLORS["text"], bg=COLORS["card"], anchor="w",
                     justify="left", wraplength=900).pack(fill="x")
    # TAB — HISTORY

    def build_history_tab(self):
        wrap = ScrollableFrame(self.main, COLORS["bg"])
        wrap.pack(fill="both", expand=True)
        body = wrap.body
        tk.Label(body, text="📜 Meal History", font=F_TITLE, fg=COLORS["text"], bg=COLORS["bg"]).pack(
            anchor="w", padx=40, pady=(30, 5))
        meals = list(enumerate(self.udata["meals"]))
        if not meals:
            tk.Label(body, text="No meals logged yet. Scan a meal to get started!", font=F_BODY,
                     fg=COLORS["muted"], bg=COLORS["bg"]).pack(anchor="w", padx=40, pady=20)
            return
        for idx, meal in reversed(meals):
            totals = meal.get("totals", {})
            card = tk.Frame(body, bg=COLORS["card"], padx=20, pady=15)
            card.pack(fill="x", padx=40, pady=8)
            top_row = tk.Frame(card, bg=COLORS["card"])
            top_row.pack(fill="x")
            tk.Label(top_row, text=f"{meal.get('date', '')}  •  {meal.get('time', '')}", font=F_H2,
                     fg=COLORS["text"], bg=COLORS["card"]).pack(side="left")
            tk.Button(top_row, text="🗑 Delete", font=F_SMALL, bd=0, bg=COLORS["card"], fg=COLORS["danger"],
                      activebackground=COLORS["card_hi"],
                      command=lambda i=idx: self.delete_meal(i)).pack(side="right")
            stats = (f"{totals.get('calories', 0):.0f} kcal  •  "
                     f"P {totals.get('protein_g', 0):.0f}g  •  "
                     f"C {totals.get('carbs_g', 0):.0f}g  •  "
                     f"F {totals.get('fats_g', 0):.0f}g")
            tk.Label(card, text=stats, font=F_BODY, fg=COLORS["muted"], bg=COLORS["card"]).pack(
                anchor="w", pady=(6, 0))
            item_names = ", ".join(it.get("name", "") for it in meal.get("items", []))
            if item_names:
                tk.Label(card, text=item_names, font=F_SMALL, fg=COLORS["text"], bg=COLORS["card"],
                         wraplength=900, justify="left").pack(anchor="w", pady=(4, 0))
    def delete_meal(self, index):
        if messagebox.askyesno("Delete", "Remove this meal from your history?"):
            del self.udata["meals"][index]
            save_user_data(self.username, self.udata)
            self.switch_tab("history")
    # TAB — TRENDS
    def build_trends_tab(self):
        wrap = ScrollableFrame(self.main, COLORS["bg"])
        wrap.pack(fill="both", expand=True)
        body = wrap.body

        tk.Label(body, text="📈 Weekly Trends", font=F_TITLE, fg=COLORS["text"], bg=COLORS["bg"]).pack(
            anchor="w", padx=40, pady=(30, 5))
        tk.Label(body, text="Calories logged over the last 7 days vs. your daily target.",
                 font=F_BODY, fg=COLORS["muted"], bg=COLORS["bg"]).pack(anchor="w", padx=40, pady=(0, 20))

        card = tk.Frame(body, bg=COLORS["card"], padx=25, pady=25)
        card.pack(fill="x", padx=40, pady=(0, 20))

        target = self.udata["profile"].get("target_calories", 2200)
        days, values = self._last_7_days_calories()
        chart = tk.Canvas(card, height=260, bg=COLORS["card"], highlightthickness=0)
        chart.pack(fill="x")
        chart.bind("<Configure>", lambda e: self._draw_trend_chart(chart, days, values, target))

        # Weekly average summary
        avg = sum(values) / len(values) if values else 0
        summary = tk.Frame(body, bg=COLORS["card"], padx=20, pady=15)
        summary.pack(fill="x", padx=40)
        tk.Label(summary, text=f"📊 7-Day Average: {avg:.0f} kcal/day  (Target: {target} kcal)",
                 font=F_H2, fg=COLORS["text"], bg=COLORS["card"]).pack(anchor="w")

    def _last_7_days_calories(self):
        today = date.today()
        days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
        totals_by_day = {d.isoformat(): 0 for d in days}
        for meal in self.udata["meals"]:
            d = meal.get("date")
            if d in totals_by_day:
                totals_by_day[d] += meal.get("totals", {}).get("calories", 0)
        labels = [d.strftime("%a") for d in days]
        values = [totals_by_day[d.isoformat()] for d in days]
        return labels, values

    def _draw_trend_chart(self, canvas, labels, values, target):
        canvas.delete("all")
        w = canvas.winfo_width() or 900
        h = 260
        pad = 30
        max_val = max(values + [target, 1])
        n = len(values)
        slot = (w - pad * 2) / n

        # target line
        target_y = h - pad - (target / max_val) * (h - pad * 2)
        canvas.create_line(pad, target_y, w - pad, target_y, fill=COLORS["muted"], dash=(4, 2))
        canvas.create_text(w - pad, target_y - 10, text=f"Target {target}", fill=COLORS["muted"],
                            font=F_SMALL, anchor="e")

        for i, (label, val) in enumerate(zip(labels, values)):
            bar_h = (val / max_val) * (h - pad * 2) if max_val else 0
            x0 = pad + i * slot + slot * 0.2
            x1 = pad + (i + 1) * slot - slot * 0.2
            y1 = h - pad
            y0 = y1 - bar_h
            color = COLORS["accent"] if val <= target else COLORS["warning"]
            canvas.create_rectangle(x0, y0, x1, y1, fill=color, width=0)
            canvas.create_text((x0 + x1) / 2, y1 + 14, text=label, fill=COLORS["muted"], font=F_SMALL)
            if val > 0:
                canvas.create_text((x0 + x1) / 2, y0 - 10, text=f"{val:.0f}", fill=COLORS["text"], font=F_SMALL)
#  ENTRY POINT
if __name__ == "__main__":
    ensure_db()
    root = tk.Tk()
    app = NutritionApp(root)
    root.mainloop()