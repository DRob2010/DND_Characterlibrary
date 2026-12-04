"""Pure Python D&D character creator desktop app."""

import tkinter as tk
from tkinter import messagebox, ttk

from database import CharacterDatabase

SPECIES = ("Human", "Elf", "Dwarf", "Halfling")
CLASSES = ("Fighter", "Wizard", "Rogue", "Cleric")
BACKGROUNDS = ("Acolyte", "Criminal", "Soldier", "Sage")
ABILITIES = ("Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma")
SKILLS = ("Acrobatics", "Animal Handling", "Arcana", "Athletics", "Deception", "History", "Insight", "Intimidation", "Investigation", "Medicine", "Nature", "Perception", "Performance", "Persuasion", "Religion", "Sleight of Hand", "Stealth", "Survival")


class CharacterCreator(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("D&D Character Creator")
        self.geometry("1200x800")
        self.minsize(900, 620)
        self.configure(bg="#171a20")
        try:
            self.database = CharacterDatabase()
            self.species_options = self.database.values("SELECT race_name FROM race ORDER BY race_name") or SPECIES
            self.class_options = self.database.values('SELECT class_name FROM "class" ORDER BY class_name') or CLASSES
            background_values = self.database.values("SELECT background_name FROM background ORDER BY background_name") or list(BACKGROUNDS)
            self.background_options = [""] + [value for value in background_values if value]
            self.alignment_options = self.database.values("SELECT first_alignment || ' / ' || second_alignment FROM alignment ORDER BY alignment_id")
            self.characters = self.database.load_characters()
        except Exception as error:
            messagebox.showerror("Database error", str(error))
            self.destroy()
            return
        self.current_character = None
        self._configure_styles()
        self._setup_scroll_bindings()
        self.protocol("WM_DELETE_WINDOW", self.close_app)
        self.show_library()

    def _load_characters(self):
        query = """
            SELECT pc.player_character_id, pc.character_name, pc.experience,
                   pc.race_id, pc.background_id, pc.alignment_id,
                   r.race_name, b.background_name,
                   a.first_alignment, a.second_alignment,
                   cc.character_class_id, cc.class_id, cc.level,
                   cl.class_name,
                   cs.strength, cs.dexterity, cs.constitution,
                   cs.intelligence, cs.wisdom, cs.charisma,
                   cst.armor_class, cst.initiative, cst.speed,
                   cst.max_hit_points, cst.current_hit_points, cst.temp_hit_points
            FROM player_character pc
            LEFT JOIN race r ON r.race_id = pc.race_id
            LEFT JOIN background b ON b.background_id = pc.background_id
            LEFT JOIN alignment a ON a.alignment_id = pc.alignment_id
            LEFT JOIN character_class cc ON cc.player_character_id = pc.player_character_id
            LEFT JOIN "class" cl ON cl.class_id = cc.class_id
            LEFT JOIN character_stats cs ON cs.player_character_id = pc.player_character_id
            LEFT JOIN character_combat_stats cst ON cst.player_character_id = pc.player_character_id
            ORDER BY pc.player_character_id
        """
        characters = []
        for row in self.db.execute(query).fetchall():
            alignment_parts = [row["first_alignment"], row["second_alignment"]]
            character = {
                "id": row["player_character_id"],
                "name": row["character_name"] or "Unnamed Character",
                "species": row["race_name"] or "",
                "race_id": row["race_id"],
                "class": row["class_name"] or "",
                "class_id": row["class_id"],
                "character_class_id": row["character_class_id"],
                "background": row["background_name"] or "",
                "background_id": row["background_id"],
                "alignment": " / ".join(str(part) for part in alignment_parts if part),
                "alignment_id": row["alignment_id"],
                "level": row["level"] or 1,
                "player": "",
                "exp": row["experience"] or 0,
                "scores": {ability: row[column] or 0 for ability, column in (("Strength", "strength"), ("Dexterity", "dexterity"), ("Constitution", "constitution"), ("Intelligence", "intelligence"), ("Wisdom", "wisdom"), ("Charisma", "charisma"))},
                "combat": {"Armor Class": row["armor_class"] or 0, "Initiative": row["initiative"] or 0, "Speed": row["speed"] or 0, "Hit Points": row["current_hit_points"] or row["max_hit_points"] or 0},
                "hit_dice_remaining": row["level"] or 1,
                "death_saves": {"successes": 0, "failures": 0},
                "skills": set(), "saving_throws": set(), "other_proficiencies": [], "personality_traits": "", "ideals": "", "bonds": "", "flaws": "", "equipment": "", "spells": "", "notes": "",
            }
            self._load_related_data(character)
            character["saving_throws"] = set(character["saving_throws"]) | set(self.database.class_details(character["class"])["saving_throws"])
            character["other_proficiencies"] = self.database.other_proficiencies_for_character(character["id"])
            characters.append(character)
        return characters

    def _load_related_data(self, character):
        character_id = character["id"]
        character["skills"] = {row[0] for row in self.db.execute("""
            SELECT s.skill FROM character_skill_proficiency csp
            JOIN skills s ON s.skills_id = csp.skills_id
            WHERE csp.player_character_id = ?
        """, (character_id,)).fetchall()}
        character["saving_throws"] = {row[0] for row in self.db.execute("""
            SELECT st.saving_throw_name FROM character_saving_throwl_proficiency cstp
            JOIN saving_throws st ON st.saving_throws_id = cstp.saving_throws_id
            WHERE cstp.player_character_id = ?
        """, (character_id,)).fetchall()}
        character["spells"] = "\n".join(row[0] for row in self.db.execute("""
            SELECT s.spell_name FROM character_spells cs
            JOIN spell s ON s.spell_id = cs.spell_id
            JOIN character_class cc ON cc.character_class_id = cs.character_class_id
            WHERE cc.player_character_id = ? ORDER BY s.level, s.spell_name
        """, (character_id,)).fetchall())
        equipment = self.db.execute("""
            SELECT e.equipment_name, ce.quantity FROM character_equipment ce
            JOIN equipment e ON e.equipment_id = ce.equipment_id
            WHERE ce.player_character_id = ? ORDER BY e.equipment_name
        """, (character_id,)).fetchall()
        character["equipment"] = "\n".join(f"{row['equipment_name']} x{row['quantity']}" for row in equipment)

    def close_app(self):
        if getattr(self, "database", None):
            self.database.close()
        self.destroy()

    def _configure_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#171a20")
        style.configure("Panel.TFrame", background="#242932")
        style.configure("Box.TFrame", background="#242932", borderwidth=2, relief="groove")
        style.configure("TLabel", background="#171a20", foreground="#f4f1e8")
        style.configure("Panel.TLabel", background="#242932", foreground="#f4f1e8")
        style.configure("Title.TLabel", background="#171a20", foreground="#e0b95c", font=("Segoe UI", 25, "bold"))
        style.configure("Heading.TLabel", background="#242932", foreground="#e0b95c", font=("Segoe UI", 14, "bold"))
        style.configure("Primary.TButton", padding=8, font=("Segoe UI", 10, "bold"))
        style.configure("TNotebook", background="#171a20", borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 9))

    def _clear(self):
        self.scroll_canvases = []
        self.active_scroll_canvas = None
        self.window_scroll_canvas = None
        for child in self.winfo_children():
            child.destroy()

    def back_to_library(self):
        self.current_character = None
        self.show_library()

    def show_library(self):
        self._clear()
        page = self._make_page_scroll_container()
        main = ttk.Frame(page)
        main.pack(fill="both", expand=True, padx=30, pady=26)
        ttk.Label(main, text="D&D Character Creator", style="Title.TLabel").pack(anchor="w")
        ttk.Label(main, text="Build, edit, and review your characters.").pack(anchor="w", pady=(4, 22))
        bar = ttk.Frame(main)
        bar.pack(fill="x")
        ttk.Label(bar, text="My Characters", style="Heading.TLabel").pack(side="left")
        buttons = ttk.Frame(bar)
        buttons.pack(side="right")
        ttk.Button(buttons, text="New Character", style="Primary.TButton", command=self.show_creator).pack(side="left", padx=(0, 8))
        self.library = tk.Listbox(main, bg="#242932", fg="#f4f1e8", selectbackground="#806426", relief="flat", highlightthickness=0, font=("Segoe UI", 12))
        self.library.pack(fill="both", expand=True, pady=16)
        self.library.bind("<Double-Button-1>", self.open_selected_character)
        for character in self.characters:
            self.library.insert(tk.END, f"{character['name']}  |  Level {character['level']} {character['species']} {character['class']}")
        ttk.Label(main, text="Double-click a character to open its sheet.").pack(anchor="w")
        self._install_scroll_bindings()

    def delete_selected_character(self):
        selected = self.library.curselection()
        if not selected:
            messagebox.showwarning("No character selected", "Select a character before deleting it.")
            return
        character = self.characters[selected[0]]
        confirmed = messagebox.askyesno(
            "Delete character",
            f"Delete {character['name']} permanently?\n\nThis removes the character and its saved records from SQLite.",
        )
        if not confirmed:
            return
        try:
            if self.database.delete_character(character["id"]):
                self.characters = self.database.load_characters()
                self.show_library()
            else:
                messagebox.showerror("Delete failed", "That character could not be found in SQLite.")
        except Exception as error:
            messagebox.showerror("Database error", f"The character was not deleted.\n\n{error}")

    def delete_current_character(self):
        character = self.current_character
        if not character:
            return
        confirmed = messagebox.askyesno(
            "Delete character",
            f"Delete {character['name']} permanently?\n\nThis removes the character and its saved records from SQLite.",
        )
        if not confirmed:
            return
        try:
            if self.database.delete_character(character["id"]):
                self.characters = self.database.load_characters()
                self.current_character = None
                self.show_library()
            else:
                messagebox.showerror("Delete failed", "That character could not be found in SQLite.")
        except Exception as error:
            messagebox.showerror("Database error", f"The character was not deleted.\n\n{error}")

    def show_creator(self):
        self._clear()
        page = self._make_page_scroll_container()
        creator = ttk.Frame(page)
        creator.pack(fill="both", expand=True, padx=30, pady=26)
        ttk.Button(creator, text="← Back to Library", command=self.back_to_library).pack(anchor="w")
        ttk.Label(creator, text="Create Character", style="Title.TLabel").pack(anchor="w", pady=(18, 20))
        form = ttk.Frame(creator, style="Panel.TFrame", padding=24)
        form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self.creator_form = form
        self.form_name = tk.StringVar()
        self.form_species = tk.StringVar(value=self.species_options[0])
        self.form_subrace = tk.StringVar()
        self.form_class = tk.StringVar(value=self.class_options[0])
        self.form_background = tk.StringVar(value=self.background_options[0])
        self.form_level = tk.IntVar(value=1)
        fields = (("Character name", self._make_textbox(form, self.form_name)), ("Race", self._make_dropdown(form, self.form_species, self.species_options, 13)), ("Class", self._make_dropdown(form, self.form_class, self.class_options, 13)), ("Background", self._make_dropdown(form, self.form_background, self.background_options, 13)))
        self.creator_field_labels = {}
        self.creator_field_widgets = {}
        for row, (label, widget) in enumerate(fields):
            label_widget = ttk.Label(form, text=label, style="Panel.TLabel")
            label_widget.grid(row=row, column=0, sticky="w", pady=7, padx=(0, 18))
            widget.grid(row=row, column=1, sticky="ew", pady=7)
            self.creator_field_labels[label] = label_widget
            self.creator_field_widgets[label] = widget
            self._disable_value_scroll(widget)
        self.form_species.trace_add("write", lambda *_args: self.update_creator_subrace_options())
        self.form_class.trace_add("write", lambda *_args: self.update_background_options())
        self.form_background.trace_add("write", lambda *_args: self.update_background_options())
        self.background_options_frame = ttk.Frame(creator, style="Panel.TFrame", padding=24)
        self.background_options_frame.pack(fill="x", pady=(0, 16))
        self.update_background_options()
        self.update_creator_subrace_options()
        scores = ttk.Frame(creator, style="Panel.TFrame", padding=24)
        scores.pack(fill="x", pady=16)
        ttk.Label(scores, text="Ability Scores", style="Heading.TLabel").pack(anchor="w", pady=(0, 12))
        score_grid = ttk.Frame(scores, style="Panel.TFrame")
        score_grid.pack(fill="x")
        self.form_scores = {}
        for column, ability in enumerate(ABILITIES):
            variable = tk.IntVar(value=10)
            self.form_scores[ability] = variable
            ttk.Label(score_grid, text=ability, style="Panel.TLabel").grid(row=0, column=column, padx=5)
            self._make_textbox(score_grid, variable, 7).grid(row=1, column=column, padx=5, pady=6)
        ttk.Button(creator, text="Save Character", style="Primary.TButton", command=self.save_new_character).pack(anchor="e")
        self._install_scroll_bindings()

    def update_background_options(self):
        if not hasattr(self, "background_options_frame"):
            return
        for widget in self.background_options_frame.winfo_children():
            widget.destroy()

        class_name = self.form_class.get()
        background_name = self.form_background.get()
        class_details = self.database.class_details(class_name)
        background_details = self.database.background_details(background_name)
        self.form_class_language_vars = []
        self.form_class_equipment_vars = []
        self.form_class_skill_vars = []
        self.form_background_language_vars = []
        self.form_background_equipment_vars = []
        ttk.Label(self.background_options_frame, text="Class and Background Options", style="Heading.TLabel").pack(anchor="w")

        def render_section(title, details, language_vars, equipment_vars):
            if not any((details["skills"], details.get("saving_throws"), details.get("tools"), details.get("weapons"), details.get("armor"), details["fixed_languages"], details["language_choice_count"], details["equipment_choices"])):
                return
            section = ttk.Frame(self.background_options_frame, style="Panel.TFrame")
            section.pack(fill="x", pady=(12, 0))
            ttk.Label(section, text=title, style="Heading.TLabel").pack(anchor="w")
            proficiency_lines = []
            if details["skills"]:
                if details.get("skill_choice_count"):
                    proficiency_lines.append(f"Choose {details['skill_choice_count']} skills from: {', '.join(details['skills'])}")
                else:
                    proficiency_lines.append(f"Skills: {', '.join(details['skills'])}")
            if details.get("saving_throws"):
                proficiency_lines.append(f"Saving throws: {', '.join(details['saving_throws'])}")
            if details.get("tools"):
                proficiency_lines.append(f"Tools: {', '.join(details['tools'])}")
            if details.get("weapons"):
                proficiency_lines.append(f"Weapons: {', '.join(details['weapons'])}")
            if details.get("armor"):
                proficiency_lines.append(f"Armor: {', '.join(details['armor'])}")
            if details["fixed_languages"]:
                proficiency_lines.append(f"Languages: {', '.join(details['fixed_languages'])}")
            if proficiency_lines:
                ttk.Label(section, text="\n".join(proficiency_lines), style="Panel.TLabel", justify="left").pack(anchor="w", pady=(6, 0))

            for index in range(details.get("skill_choice_count", 0)):
                row = ttk.Frame(section, style="Panel.TFrame")
                row.pack(fill="x", pady=(8, 0))
                ttk.Label(row, text=f"Choose skill {index + 1}", style="Panel.TLabel").pack(side="left", padx=(0, 12))
                variable = tk.StringVar()
                if title == "Class":
                    self.form_class_skill_vars.append(variable)
                self._make_dropdown(row, variable, [""] + details["skills"], 22).pack(side="left")

            for index in range(details["language_choice_count"]):
                row = ttk.Frame(section, style="Panel.TFrame")
                row.pack(fill="x", pady=(8, 0))
                ttk.Label(row, text=f"Choose language {index + 1}", style="Panel.TLabel").pack(side="left", padx=(0, 12))
                variable = tk.StringVar()
                language_vars.append(variable)
                self._make_dropdown(row, variable, [""] + details["language_options"], 18).pack(side="left")

            for choice in details["equipment_choices"]:
                for index in range(choice["choose_count"]):
                    row = ttk.Frame(section, style="Panel.TFrame")
                    row.pack(fill="x", pady=(8, 0))
                    label = choice["name"] if choice["choose_count"] == 1 else f"{choice['name']} {index + 1}"
                    ttk.Label(row, text=label, style="Panel.TLabel").pack(side="left", padx=(0, 12))
                    variable = tk.StringVar()
                    equipment_vars.append((variable, choice["options"]))
                    option_labels = [""] + [option["label"] for option in choice["options"]]
                    self._make_dropdown(row, variable, option_labels, 22).pack(side="left")

        render_section("Class", class_details, self.form_class_language_vars, self.form_class_equipment_vars)
        if background_name:
            render_section("Background", background_details, self.form_background_language_vars, self.form_background_equipment_vars)
        elif not class_name:
            ttk.Label(self.background_options_frame, text="Select a class or background to see its options.", style="Panel.TLabel").pack(anchor="w", pady=(8, 0))

    def save_new_character(self):
        if not self.form_name.get().strip():
            messagebox.showerror("Missing name", "Enter a character name.")
            return
        class_details = self.database.class_details(self.form_class.get())
        background_details = self.database.background_details(self.form_background.get())
        class_languages = [variable.get() for variable in self.form_class_language_vars]
        background_languages = [variable.get() for variable in self.form_background_language_vars]
        selected_languages = class_languages + background_languages
        if any(not language for language in selected_languages):
            messagebox.showerror("Missing language", "Choose all required class and background languages.")
            return
        selected_class_skills = [variable.get() for variable in self.form_class_skill_vars]
        if any(not skill for skill in selected_class_skills):
            messagebox.showerror("Missing skill", "Choose all required class skills.")
            return
        selected_equipment = []
        for variable, options in self.form_class_equipment_vars + self.form_background_equipment_vars:
            selected_label = variable.get()
            if not selected_label:
                messagebox.showerror("Missing equipment", "Choose all required class and background equipment.")
                return
            selected_equipment.extend(option for option in options if option["label"] == selected_label)
        equipment_text = "\n".join(f"{option['equipment']} x{option['quantity']}" for option in selected_equipment)
        fixed_languages = class_details["fixed_languages"] + background_details["fixed_languages"]
        all_languages = fixed_languages + selected_languages
        notes = f"Languages: {', '.join(all_languages)}" if all_languages else ""
        other_proficiencies = self.database.other_proficiencies_for_selection(
            self.form_class.get(), self.form_background.get(), selected_languages
        )
        self.characters.append({
            "name": self.form_name.get().strip(),
            "species": self.form_species.get(),
            "class": self.form_class.get(),
            "subclass": "",
            "background": self.form_background.get(),
            "level": int(self.form_level.get()),
            "player": "",
            "subrace": self.form_subrace.get(),
            "alignment": "",
            "exp": 0,
            "scores": {key: value.get() for key, value in self.form_scores.items()},
            "combat": {"Armor Class": 10, "Initiative": 0, "Speed": 30, "Hit Points": 0, "Max Hit Points": 0, "Temporary Hit Points": 0},
            "hit_dice_remaining": int(self.form_level.get()),
            "death_saves": {"successes": 0, "failures": 0},
            "skills": set(selected_class_skills + background_details["skills"]),
            "saving_throws": set(class_details["saving_throws"]),
            "other_proficiencies": other_proficiencies,
            "personality_traits": "",
            "ideals": "",
            "bonds": "",
            "flaws": "",
            "notes": notes,
            "equipment": equipment_text,
            "spells": "",
            "attacks": "",
            "features": [],
        })
        self.show_library()

    def open_selected_character(self, _event=None):
        selected = self.library.curselection()
        if selected:
            self.open_sheet(selected[0])

    def open_sheet(self, index):
        self.current_character = self.characters[index]
        self._clear()
        sheet_container = ttk.Frame(self)
        sheet_container.pack(fill="both", expand=True, padx=24, pady=20)
        sheet_container.columnconfigure(0, weight=1)
        sheet_container.rowconfigure(0, weight=1)
        window_canvas = tk.Canvas(sheet_container, background="#171a20", highlightthickness=0, borderwidth=0)
        window_canvas.grid(row=0, column=0, sticky="nsew")
        self._bind_page_canvas_scroll(window_canvas)
        window_scrollbar = ttk.Scrollbar(sheet_container, orient="vertical", command=window_canvas.yview)
        window_scrollbar.grid(row=0, column=1, sticky="ns")
        window_canvas.configure(yscrollcommand=window_scrollbar.set)
        sheet = ttk.Frame(window_canvas, style="Panel.TFrame", padding=24)
        sheet_window = window_canvas.create_window((0, 0), window=sheet, anchor="nw")

        def update_window_region(_event=None):
            window_canvas.configure(scrollregion=window_canvas.bbox("all"))

        def resize_window_content(event):
            window_canvas.itemconfigure(sheet_window, width=event.width)

        sheet.bind("<Configure>", update_window_region)
        window_canvas.bind("<Configure>", resize_window_content)
        self.window_scroll_canvas = window_canvas
        top = ttk.Frame(sheet)
        top.pack(fill="x", pady=(0, 12))
        ttk.Button(top, text="← Back to Library", command=self.back_to_library).pack(side="left")
        sheet_actions = ttk.Frame(top)
        sheet_actions.pack(side="right")
        ttk.Button(sheet_actions, text="Delete Character", command=self.delete_current_character).pack(side="left", padx=(0, 8))
        ttk.Button(sheet_actions, text="Save Changes", style="Primary.TButton", command=self.save_sheet).pack(side="left")
        identity = ttk.Frame(sheet, style="Panel.TFrame", padding=14)
        identity.pack(fill="x", pady=(0, 12))
        identity.columnconfigure(1, weight=1)
        c = self.current_character
        self.sheet_name = tk.StringVar(value=c["name"])
        self.sheet_class = tk.StringVar(value=c["class"])
        self.sheet_subclass = tk.StringVar(value=c.get("subclass", ""))
        self.sheet_level = tk.IntVar(value=c["level"])
        self.sheet_background = tk.StringVar(value=c["background"])
        self.sheet_player = tk.StringVar(value=c["player"])
        self.sheet_species = tk.StringVar(value=c["species"])
        self.sheet_subrace = tk.StringVar(value=c.get("subrace", ""))
        self.sheet_alignment = tk.StringVar(value=c["alignment"])
        self.sheet_exp = tk.IntVar(value=c["exp"])

        name_box = ttk.Frame(identity, style="Box.TFrame", padding=12)
        name_box.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        ttk.Label(name_box, text="Character Name", style="Panel.TLabel").pack(anchor="w", pady=(0, 6))
        self._make_textbox(name_box, self.sheet_name, 24).pack(fill="x")

        details_box = ttk.Frame(identity, style="Box.TFrame", padding=10)
        details_box.grid(row=0, column=1, sticky="ew")
        for column in (1, 3, 5, 7):
            details_box.columnconfigure(column, weight=1)

        def add_detail(row, label_column, label, variable, values=None, minimum=None, maximum=None):
            ttk.Label(details_box, text=label, style="Panel.TLabel").grid(row=row, column=label_column, sticky="w", padx=(6, 4), pady=5)
            if minimum is not None:
                widget = self._make_textbox(details_box, variable, 8)
            elif values:
                widget = self._make_dropdown(details_box, variable, values, 13)
            else:
                widget = self._make_textbox(details_box, variable, 14)
            widget.grid(row=row, column=label_column + 1, sticky="ew", padx=(0, 8), pady=5)
            self._disable_value_scroll(widget)
            return widget

        add_detail(0, 0, "Class", self.sheet_class, self.class_options)
        self.sheet_subclass_widget = add_detail(0, 2, "Subclass", self.sheet_subclass, self.database.subclasses_for_class(c["class"]))
        add_detail(0, 4, "Level", self.sheet_level, minimum=1, maximum=20)
        add_detail(0, 6, "Background", self.sheet_background, self.background_options)
        add_detail(1, 0, "Race", self.sheet_species, self.species_options)
        self.sheet_subrace_widget = add_detail(1, 2, "Subrace", self.sheet_subrace, self.database.subraces_for_race(c["species"]))
        add_detail(1, 4, "Alignment", self.sheet_alignment, self.alignment_options)
        add_detail(1, 6, "EXP", self.sheet_exp, minimum=0, maximum=1000000)
        tabs = ttk.Notebook(sheet)
        tabs.pack(fill="both", expand=True)
        stats = ttk.Frame(tabs, style="Panel.TFrame", padding=14)
        bio = ttk.Frame(tabs, style="Panel.TFrame", padding=14)
        spells = ttk.Frame(tabs, style="Panel.TFrame", padding=14)
        stats_tab, bio_tab, spells_tab = stats, bio, spells
        tabs.add(stats_tab, text="Stats")
        tabs.add(bio_tab, text="Bio")
        tabs.add(spells_tab, text="Spells")
        self._build_stats(stats)
        self._build_bio(bio)
        self._build_spells(spells)
        self.sheet_species.trace_add("write", lambda *_args: self.refresh_features())
        self.sheet_class.trace_add("write", lambda *_args: self.refresh_features())
        self.sheet_class.trace_add("write", lambda *_args: self.refresh_spell_cards())
        self.sheet_level.trace_add("write", lambda *_args: self.refresh_features())
        self.sheet_subrace.trace_add("write", lambda *_args: self.refresh_features())
        self.sheet_subclass.trace_add("write", lambda *_args: self.refresh_features())
        self.sheet_species.trace_add("write", lambda *_args: self.update_subrace_options())
        self.sheet_class.trace_add("write", lambda *_args: self.update_subclass_options())
        self._install_scroll_bindings()

    def _make_page_scroll_container(self):
        """Create the scrollable page used by the library and creator views."""
        outer = ttk.Frame(self)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        canvas = tk.Canvas(outer, background="#171a20", highlightthickness=0, borderwidth=0)
        canvas.grid(row=0, column=0, sticky="nsew")
        self._bind_page_canvas_scroll(canvas)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=scrollbar.set)

        inner = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        self.window_scroll_canvas = canvas

        def update_region(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def resize_inner(event):
            canvas.itemconfigure(window_id, width=event.width)

        inner.bind("<Configure>", update_region)
        canvas.bind("<Configure>", resize_inner)
        return inner

    def _bind_page_canvas_scroll(self, canvas):
        """Give page canvases the same direct wheel behavior as Text widgets."""
        canvas.bind("<MouseWheel>", lambda event: self._scroll_canvas(canvas, event), add="+")
        canvas.bind("<Button-4>", lambda event: self._scroll_canvas(canvas, event), add="+")
        canvas.bind("<Button-5>", lambda event: self._scroll_canvas(canvas, event), add="+")

    @staticmethod
    def _scroll_canvas(canvas, event):
        delta = getattr(event, "delta", 0)
        number = getattr(event, "num", None)
        if number == 4 or delta > 0:
            units = -max(1, round(abs(delta) / 120))
        elif number == 5 or delta < 0:
            units = max(1, round(abs(delta) / 120))
        else:
            units = 1
        canvas.yview_scroll(units, "units")
        return "break"

    def _setup_scroll_bindings(self):
        """Keep mouse-wheel bindings active while the app is running.

        The handler safely does nothing on screens that do not currently have
        a scrollable sheet canvas.
        """
        # Tkinter exposes most Windows touchpad gestures as MouseWheel.
        # Give that input a named virtual event for touchpad-specific handling.
        self.event_add("<<TouchpadScroll>>", "<MouseWheel>")
        self.bind_all("<<TouchpadScroll>>", self._scroll_window, add="+")
        self.bind_all("<Button-4>", self._scroll_window, add="+")
        self.bind_all("<Button-5>", self._scroll_window, add="+")
        for sequence in ("<Up>", "<Down>", "<Prior>", "<Next>", "<Home>", "<End>", "<space>", "<Shift-space>"):
            self.bind_all(sequence, self._scroll_window_key, add="+")
        self.bind_all("<Button-1>", self._clear_clickaway_focus, add="+")
        self.bind_class("ScrollAnywhere", "<<TouchpadScroll>>", self._scroll_window, add="+")
        self.bind_class("ScrollAnywhere", "<Button-4>", self._scroll_window, add="+")
        self.bind_class("ScrollAnywhere", "<Button-5>", self._scroll_window, add="+")
        for widget_class in ("Spinbox", "TSpinbox", "TCombobox", "Entry", "TEntry"):
            # Replace Tk's native wheel behavior so a touchpad gesture cannot
            # increment/decrement or change the selection.
            self.bind_class(widget_class, "<<TouchpadScroll>>", self._block_control_scroll)
            self.bind_class(widget_class, "<MouseWheel>", self._block_control_scroll)
            self.bind_class(widget_class, "<Button-4>", self._block_control_scroll)
            self.bind_class(widget_class, "<Button-5>", self._block_control_scroll)
        self.bind_class("NoValueScroll", "<<TouchpadScroll>>", self._block_control_scroll)
        self.bind_class("NoValueScroll", "<MouseWheel>", self._block_control_scroll)
        self.bind_class("NoValueScroll", "<Button-4>", self._block_control_scroll)
        self.bind_class("NoValueScroll", "<Button-5>", self._block_control_scroll)

    @staticmethod
    def _make_dropdown(parent, variable, values, width):
        widget = tk.OptionMenu(parent, variable, *(values or ("",)))
        widget.configure(width=width, anchor="w", bg="#242932", fg="#f4f1e8", activebackground="#806426", activeforeground="#ffffff", highlightthickness=0, relief="flat")
        widget.option_menu_variable = variable
        return widget

    @staticmethod
    def _make_textbox(parent, variable, width=None):
        options = {
            "textvariable": variable,
            "bg": "#1d222a",
            "fg": "#f4f1e8",
            "insertbackground": "#f4f1e8",
            "relief": "flat",
            "highlightthickness": 1,
            "highlightbackground": "#4a5361",
            "highlightcolor": "#e0b95c",
            "font": ("Segoe UI", 10),
        }
        if width is not None:
            options["width"] = width
        return tk.Entry(parent, **options)

    @staticmethod
    def _set_dropdown_values(widget, values):
        menu = widget["menu"]
        menu.delete(0, "end")
        for value in values:
            menu.add_radiobutton(label=value, variable=widget.option_menu_variable, value=value)

    @staticmethod
    def _block_control_scroll(_event):
        return "break"

    @staticmethod
    def _disable_value_scroll(widget):
        if widget.winfo_class() not in {"Spinbox", "TSpinbox", "TCombobox"}:
            return
        for sequence in ("<MouseWheel>", "<Shift-MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, CharacterCreator._block_control_scroll)

    def _install_scroll_bindings(self, widget=None):
        """Put the scroll handler before child-widget bindings."""
        widget = widget or self
        tags = widget.bindtags()
        if "ScrollAnywhere" not in tags:
            widget.bindtags(("ScrollAnywhere",) + tags)
        if widget.winfo_class() in {"Spinbox", "TSpinbox", "TCombobox"}:
            tags = widget.bindtags()
            if "NoValueScroll" not in tags:
                widget.bindtags(("NoValueScroll",) + tags)
        # Bind directly as well as through the custom bind tag. This handles
        # widgets that stop wheel events instead of allowing them to bubble.
        for sequence in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            widget.bind(sequence, self._scroll_window, add="+")
        for child in widget.winfo_children():
            self._install_scroll_bindings(child)

    def _clear_clickaway_focus(self, event):
        """Remove the insertion cursor when clicking outside an input widget."""
        focusable_classes = {
            "Entry", "TEntry", "Text", "TSpinbox", "TCombobox", "Listbox",
        }
        if event.widget.winfo_class() in focusable_classes:
            return
        self.after_idle(self.focus_set)

    def _scroll_window_key(self, event):
        """Support keyboard scrolling without interfering with text editing."""
        if event.widget.winfo_class() in {"Entry", "TEntry", "Text", "TSpinbox", "TCombobox"}:
            return

        amounts = {
            "Up": -1,
            "Down": 1,
            "Prior": -1,
            "Next": 1,
            "space": 1,
            "Home": -999999,
            "End": 999999,
        }
        amount = amounts.get(event.keysym)
        if amount is None:
            return
        canvas = getattr(self, "window_scroll_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        if event.keysym in {"Prior", "Next", "space"}:
            amount *= max(1, canvas.winfo_height() // 30)
        canvas.yview_scroll(amount, "units")
        return "break"

    def update_subrace_options(self):
        choices = self.database.subraces_for_race(self.sheet_species.get())
        self._set_dropdown_values(self.sheet_subrace_widget, choices or [""])
        if self.sheet_subrace.get() not in choices:
            self.sheet_subrace.set(choices[0] if choices else "")

    def update_creator_subrace_options(self):
        choices = self.database.subraces_for_race(self.form_species.get())
        label = getattr(self, "form_subrace_label", None)
        widget = getattr(self, "form_subrace_widget", None)
        if not choices:
            self.form_subrace.set("")
            if label is not None and label.winfo_exists():
                label.destroy()
            if widget is not None and widget.winfo_exists():
                widget.destroy()
            self.form_subrace_label = None
            self.form_subrace_widget = None
            for name, row in (("Class", 2), ("Background", 3)):
                self.creator_field_labels[name].grid(row=row, column=0, sticky="w", pady=7, padx=(0, 18))
                self.creator_field_widgets[name].grid(row=row, column=1, sticky="ew", pady=7)
            return

        for name, row in (("Class", 3), ("Background", 4)):
            self.creator_field_labels[name].grid(row=row, column=0, sticky="w", pady=7, padx=(0, 18))
            self.creator_field_widgets[name].grid(row=row, column=1, sticky="ew", pady=7)

        if widget is None or not widget.winfo_exists():
            self.form_subrace_label = ttk.Label(self.creator_form, text="Subrace", style="Panel.TLabel")
            self.form_subrace_label.grid(row=2, column=0, sticky="w", pady=7, padx=(30, 18))
            self.form_subrace_widget = self._make_dropdown(self.creator_form, self.form_subrace, choices, 13)
            self.form_subrace_widget.grid(row=2, column=1, sticky="ew", pady=7, padx=(30, 0))
        else:
            self._set_dropdown_values(widget, choices)

        if self.form_subrace.get() not in choices:
            self.form_subrace.set(choices[0])

    def update_subclass_options(self):
        choices = self.database.subclasses_for_class(self.sheet_class.get())
        self._set_dropdown_values(self.sheet_subclass_widget, choices or [""])
        if self.sheet_subclass.get() not in choices:
            self.sheet_subclass.set(choices[0] if choices else "")

    def _make_scrollable_tab(self, notebook, title):
        outer = ttk.Frame(notebook, style="Panel.TFrame")
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)
        canvas = tk.Canvas(outer, background="#242932", highlightthickness=0, borderwidth=0)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=scrollbar.set)
        self.scroll_canvases.append(canvas)
        inner = ttk.Frame(canvas, style="Panel.TFrame", padding=14)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")

        def update_region(_event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def resize_inner(event):
            canvas.itemconfigure(window_id, width=event.width)

        inner.bind("<Configure>", update_region)
        canvas.bind("<Configure>", resize_inner)
        return outer, inner, canvas

    def _scroll_active_tab(self, event):
        event_number = getattr(event, "num", None)
        event_delta = getattr(event, "delta", 0)
        if event_number == 4:
            scroll_units = -1
        elif event_number == 5:
            scroll_units = 1
        elif event_delta > 0:
            scroll_units = -max(1, round(abs(event_delta) / 120))
        elif event_delta < 0:
            scroll_units = max(1, round(abs(event_delta) / 120))
        else:
            # Some touchpads report a wheel event with a zero delta.
            scroll_units = 1

        canvas = getattr(self, "active_scroll_canvas", None)
        if canvas is not None and canvas.winfo_exists():
            canvas.yview_scroll(scroll_units, "units")

    def _scroll_window(self, event):
        # Do not let wheel/touchpad scrolling change numeric fields or open
        # dropdown selections.
        try:
            widget = self.winfo_containing(self.winfo_pointerx(), self.winfo_pointery())
        except tk.TclError:
            widget = event.widget
        while widget is not None:
            if widget.winfo_class() in {"Spinbox", "TSpinbox", "TCombobox"}:
                return "break"
            widget = getattr(widget, "master", None)

        event_number = getattr(event, "num", None)
        event_delta = getattr(event, "delta", 0)
        if event_number == 4 or event_delta > 0:
            scroll_units = -max(1, round(abs(event_delta) / 120))
        elif event_number == 5 or event_delta < 0:
            scroll_units = max(1, round(abs(event_delta) / 120))
        else:
            scroll_units = 1
        canvas = getattr(self, "window_scroll_canvas", None)
        if canvas is not None and canvas.winfo_exists():
            canvas.yview_scroll(scroll_units, "units")
            return "break"

    def _build_stats(self, parent):
        for column, weight in enumerate((1, 1, 1)):
            parent.columnconfigure(column, weight=weight, uniform="stats_columns")
        parent.rowconfigure(0, weight=1)
        parent.rowconfigure(1, weight=0)

        left_column = ttk.Frame(parent, style="Panel.TFrame")
        left_column.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        left_column.columnconfigure(0, weight=1)
        left_column.columnconfigure(1, weight=1)
        left_column.rowconfigure(0, weight=1)
        left_column.rowconfigure(1, weight=1)

        score_box = ttk.Frame(left_column, style="Box.TFrame", padding=14)
        score_box.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 6), pady=(0, 8))
        ttk.Label(score_box, text="Ability Scores", style="Heading.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 8))
        score_box.columnconfigure(0, weight=1)
        self.sheet_scores = {}
        for index, ability in enumerate(ABILITIES):
            score = tk.IntVar(value=self.current_character["scores"].get(ability, 10))
            self.sheet_scores[ability] = score
            card = ttk.Frame(score_box, style="Box.TFrame", padding=8)
            card.grid(row=1 + index, column=0, sticky="ew", padx=3, pady=4)
            ttk.Label(card, text=ability.upper(), style="Panel.TLabel", anchor="center").pack(fill="x")
            modifier_label = ttk.Label(card, text=self._modifier_text(score.get()), style="Panel.TLabel", anchor="center", font=("Segoe UI", 18, "bold"))
            modifier_label.pack(fill="x", pady=(8, 6))
            score_entry = self._make_textbox(card, score, 4)
            score_entry.pack(anchor="center")

            def refresh_score(*_args, variable=score, label=modifier_label):
                try:
                    label.configure(text=self._modifier_text(variable.get()))
                except (ValueError, tk.TclError):
                    pass

            score.trace_add("write", refresh_score)

        support_column = ttk.Frame(left_column, style="Panel.TFrame")
        support_column.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=(6, 0))
        support_column.columnconfigure(0, weight=1)
        support_column.rowconfigure(1, weight=1)

        saving_box = ttk.Frame(support_column, style="Box.TFrame", padding=14)
        saving_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(saving_box, text="Saving Throws", style="Heading.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.save_throw_vars = {}
        for index, ability in enumerate(ABILITIES):
            save_var = tk.BooleanVar(value=ability in self.current_character["saving_throws"])
            self.save_throw_vars[ability] = save_var
            ttk.Checkbutton(saving_box, text=ability, variable=save_var).grid(row=1 + index, column=0, sticky="w", padx=4, pady=2)

        skills = ttk.Frame(support_column, style="Box.TFrame", padding=14)
        skills.grid(row=1, column=0, sticky="nsew", pady=8)
        ttk.Label(skills, text="Skills", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
        self.skill_vars = {}
        for index, skill in enumerate(SKILLS):
            skill_var = tk.BooleanVar(value=skill in self.current_character["skills"])
            self.skill_vars[skill] = skill_var
            ttk.Checkbutton(skills, text=skill, variable=skill_var).grid(row=1 + index, column=0, sticky="w", padx=4, pady=2)

        middle_column = ttk.Frame(parent, style="Panel.TFrame")
        middle_column.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        middle_column.columnconfigure(0, weight=1)
        middle_column.rowconfigure(2, weight=1)
        combat = ttk.Frame(middle_column, style="Box.TFrame", padding=14)
        combat.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        combat.rowconfigure(4, weight=1)
        for column in range(3):
            combat.columnconfigure(column, weight=1, uniform="combat_cards")
        ttk.Label(combat, text="Combat Statistics", style="Heading.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.combat_vars = {}
        combat_labels = (("Armor Class", "AC"), ("Initiative", "Init"), ("Speed", "Speed"))
        for index, (key, display) in enumerate(combat_labels):
            card = ttk.Frame(combat, style="Panel.TFrame", padding=8)
            card.grid(row=1, column=index, sticky="nsew", padx=3, pady=3)
            ttk.Label(card, text=display, style="Panel.TLabel").pack(anchor="w")
            combat_var = tk.IntVar(value=self.current_character["combat"].get(key, 0))
            self.combat_vars[key] = combat_var
            self._make_textbox(card, combat_var, 8).pack(fill="x", pady=(4, 0))

        health_card = ttk.Frame(combat, style="Panel.TFrame", padding=8)
        health_card.grid(row=2, column=0, columnspan=3, sticky="ew", padx=3, pady=3)
        ttk.Label(health_card, text="Health / Max Health", style="Panel.TLabel").pack(anchor="w")
        health_fields = ttk.Frame(health_card, style="Panel.TFrame")
        health_fields.pack(fill="x", pady=(4, 0))
        for key, label in (("Hit Points", "Current HP"), ("Max Hit Points", "Max HP")):
            field = ttk.Frame(health_fields, style="Panel.TFrame")
            field.pack(side="left", fill="x", expand=True, padx=(0, 6))
            ttk.Label(field, text=label, style="Panel.TLabel").pack(anchor="w")
            combat_var = tk.IntVar(value=self.current_character["combat"].get(key, 0))
            self.combat_vars[key] = combat_var
            self._make_textbox(field, combat_var, 8).pack(fill="x", pady=(3, 0))

        temporary_card = ttk.Frame(combat, style="Panel.TFrame", padding=8)
        temporary_card.grid(row=3, column=0, columnspan=3, sticky="ew", padx=3, pady=3)
        ttk.Label(temporary_card, text="Temporary HP", style="Panel.TLabel").pack(anchor="w")
        temporary_var = tk.IntVar(value=self.current_character["combat"].get("Temporary Hit Points", 0))
        self.combat_vars["Temporary Hit Points"] = temporary_var
        self._make_textbox(temporary_card, temporary_var, 8).pack(anchor="w", pady=(3, 0))

        hit_dice_card = ttk.Frame(combat, style="Panel.TFrame", padding=8)
        hit_dice_card.grid(row=4, column=0, sticky="nsew", padx=3, pady=3)
        ttk.Label(hit_dice_card, text="Hit Dice", style="Panel.TLabel").pack(anchor="w")
        hit_die = self.database.class_hit_die(self.sheet_class.get())
        hit_dice_total = int(self.sheet_level.get())
        ttk.Label(hit_dice_card, text=f"Total: {hit_dice_total}{hit_die}", style="Panel.TLabel").pack(anchor="w", pady=(8, 0))
        ttk.Label(hit_dice_card, text="Remaining", style="Panel.TLabel").pack(anchor="w", pady=(6, 0))
        self.hit_dice_remaining_var = tk.IntVar(value=min(self.current_character.get("hit_dice_remaining", hit_dice_total), hit_dice_total))
        ttk.Spinbox(hit_dice_card, from_=0, to=hit_dice_total, textvariable=self.hit_dice_remaining_var, width=6).pack(anchor="w", pady=(3, 0))

        death_card = ttk.Frame(combat, style="Panel.TFrame", padding=8)
        death_card.grid(row=4, column=1, columnspan=2, sticky="nsew", padx=3, pady=3)
        death_card.columnconfigure(0, weight=1)
        ttk.Label(death_card, text="Death Saves", style="Panel.TLabel").pack(anchor="w")
        death_saves = self.current_character.get("death_saves", {})
        self.death_save_success_vars = []
        self.death_save_failure_vars = []
        ttk.Label(death_card, text="Successes", style="Panel.TLabel").pack(anchor="w", pady=(6, 0))
        success_frame = ttk.Frame(death_card, style="Panel.TFrame")
        success_frame.pack(fill="x")
        for index in range(3):
            success_frame.columnconfigure(index, weight=1, uniform="death_save_success")
            variable = tk.BooleanVar(value=index < death_saves.get("successes", 0))
            self.death_save_success_vars.append(variable)
            ttk.Checkbutton(success_frame, text=str(index + 1), variable=variable, padding=0).grid(row=0, column=index, sticky="w", padx=1)
        ttk.Label(death_card, text="Failures", style="Panel.TLabel").pack(anchor="w", pady=(4, 0))
        failure_frame = ttk.Frame(death_card, style="Panel.TFrame")
        failure_frame.pack(fill="x")
        for index in range(3):
            failure_frame.columnconfigure(index, weight=1, uniform="death_save_failure")
            variable = tk.BooleanVar(value=index < death_saves.get("failures", 0))
            self.death_save_failure_vars.append(variable)
            ttk.Checkbutton(failure_frame, text=str(index + 1), variable=variable, padding=0).grid(row=0, column=index, sticky="w", padx=1)

        for row, title in ((1, "Attacks & Actions"), (2, "Equipment")):
            box = ttk.Frame(middle_column, style="Box.TFrame", padding=14)
            box.grid(row=row, column=0, sticky="nsew", pady=8)
            box.columnconfigure(0, weight=1)
            ttk.Label(box, text=title, style="Heading.TLabel").pack(anchor="w")
            if title == "Equipment":
                action_bar = ttk.Frame(box, style="Box.TFrame")
                action_bar.pack(fill="x", pady=(6, 0))
                ttk.Button(action_bar, text="Add Row", command=self.add_equipment_row).pack(side="left", padx=(0, 4))
                ttk.Button(action_bar, text="Replace", command=self.update_equipment_row).pack(side="left", padx=4)
                ttk.Button(action_bar, text="Delete", command=self.remove_equipment_row).pack(side="left", padx=4)
                self.equipment_table = ttk.Treeview(box, columns=("item", "quantity"), show="headings", height=6)
                self.equipment_table.heading("item", text="Equipment")
                self.equipment_table.heading("quantity", text="Quantity")
                self.equipment_table.column("item", anchor="w", width=180)
                self.equipment_table.column("quantity", anchor="center", width=70)
                self.equipment_table.pack(fill="x", pady=(8, 0))
                equipment_lines = [line for line in self.current_character.get("equipment", "").splitlines() if line.strip()]
                for line in equipment_lines:
                    parts = line.rsplit(" x", 1)
                    if len(parts) == 2 and parts[1].strip().isdigit():
                        self.equipment_table.insert("", "end", values=(parts[0].strip(), parts[1].strip()))
                    else:
                        self.equipment_table.insert("", "end", values=(line.strip(), 1))
                self.equipment_table.bind("<<TreeviewSelect>>", self._load_selected_equipment)
                self.equipment_item_var = tk.StringVar()
                self.equipment_quantity_var = tk.StringVar(value="1")
                editor = ttk.Frame(box, style="Box.TFrame")
                editor.pack(fill="x", pady=(8, 0))
                ttk.Label(editor, text="Item", style="Panel.TLabel").pack(side="left", padx=(0, 4))
                ttk.Entry(editor, textvariable=self.equipment_item_var, width=22).pack(side="left", padx=(0, 8))
                ttk.Label(editor, text="Qty", style="Panel.TLabel").pack(side="left", padx=(0, 4))
                ttk.Spinbox(editor, from_=1, to=999, textvariable=self.equipment_quantity_var, width=5).pack(side="left", padx=(0, 8))
            elif title == "Attacks & Actions":
                self.attacks_table = ttk.Treeview(box, columns=("weapon", "attack", "damage"), show="headings", height=5)
                self.attacks_table.heading("weapon", text="Weapon")
                self.attacks_table.heading("attack", text="Attack Roll")
                self.attacks_table.heading("damage", text="Damage Roll")
                self.attacks_table.column("weapon", anchor="w", width=130)
                self.attacks_table.column("attack", anchor="center", width=95)
                self.attacks_table.column("damage", anchor="center", width=160)
                self.attacks_table.pack(fill="x", pady=(8, 0))
                self._refresh_attacks_table()
            else:
                ttk.Label(box, text=f"{title}: Coming Soon", style="Panel.TLabel").pack(anchor="w", pady=(8, 0))

        right_column = ttk.Frame(parent, style="Panel.TFrame")
        right_column.grid(row=0, column=2, sticky="nsew", padx=5, pady=5)
        right_column.columnconfigure(0, weight=1)
        right_column.rowconfigure(1, weight=1)
        features = ttk.Frame(right_column, style="Box.TFrame", padding=14)
        features.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        ttk.Label(features, text="Features", style="Heading.TLabel").pack(anchor="w")
        self.features_text = tk.Text(features, height=14, width=28, wrap="word", bg="#1d222a", fg="#f4f1e8", insertbackground="white", relief="flat", highlightthickness=0)
        self.features_text.tag_configure("feature_name", foreground="#e0b95c", font=("Segoe UI", 10, "bold"))
        self.features_text.pack(fill="both", expand=True, pady=(8, 0))
        traits = ttk.Frame(right_column, style="Box.TFrame", padding=14)
        traits.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(traits, text="Traits", style="Heading.TLabel").pack(anchor="w")
        self.trait_texts = {}
        for key, label in (("personality_traits", "Personality Traits"), ("ideals", "Ideals"), ("bonds", "Bonds"), ("flaws", "Flaws")):
            ttk.Label(traits, text=label, style="Panel.TLabel").pack(anchor="w", pady=(8, 0))
            text_box = tk.Text(traits, height=2, width=28, wrap="word", bg="#1d222a", fg="#f4f1e8", insertbackground="white", relief="flat", highlightthickness=0)
            text_box.insert("1.0", self.current_character.get(key, ""))
            text_box.pack(fill="x", pady=(3, 0))
            self.trait_texts[key] = text_box

        other_proficiencies = ttk.Frame(parent, style="Box.TFrame", padding=14)
        other_proficiencies.grid(row=1, column=0, sticky="ew", padx=5, pady=(3, 5))
        ttk.Label(other_proficiencies, text="Other Proficiencies", style="Heading.TLabel").pack(anchor="w")
        proficiency_lines = self.current_character.get("other_proficiencies", [])
        if proficiency_lines:
            for line in proficiency_lines:
                ttk.Label(other_proficiencies, text=line, style="Panel.TLabel", justify="left").pack(anchor="w", pady=(6, 0))
        else:
            ttk.Label(other_proficiencies, text="No additional proficiencies recorded.", style="Panel.TLabel").pack(anchor="w", pady=(8, 0))
        self.refresh_features()

    def _load_selected_equipment(self, _event=None):
        selected = self.equipment_table.selection()
        if not selected:
            return
        item, quantity = self.equipment_table.item(selected[0], "values")
        self.equipment_item_var.set(item)
        self.equipment_quantity_var.set(quantity)

    def add_equipment_row(self):
        item = self.equipment_item_var.get().strip()
        if not item:
            messagebox.showerror("Missing equipment", "Enter an equipment name.")
            return
        try:
            quantity = int(self.equipment_quantity_var.get())
            if quantity < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid quantity", "Quantity must be a whole number greater than zero.")
            return
        self.equipment_table.insert("", "end", values=(item, quantity))
        self.equipment_item_var.set("")
        self.equipment_quantity_var.set("1")
        self._sync_equipment_from_table()

    def update_equipment_row(self):
        selected = self.equipment_table.selection()
        if not selected:
            messagebox.showerror("No row selected", "Select an equipment row to update.")
            return
        item = self.equipment_item_var.get().strip()
        if not item:
            messagebox.showerror("Missing equipment", "Enter an equipment name.")
            return
        try:
            quantity = int(self.equipment_quantity_var.get())
            if quantity < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid quantity", "Quantity must be a whole number greater than zero.")
            return
        self.equipment_table.item(selected[0], values=(item, quantity))
        self._sync_equipment_from_table()

    def remove_equipment_row(self):
        selected = self.equipment_table.selection()
        if selected:
            self.equipment_table.delete(*selected)
            self.equipment_item_var.set("")
            self.equipment_quantity_var.set("1")
            self._sync_equipment_from_table()

    def _sync_equipment_from_table(self):
        rows = [self.equipment_table.item(item_id, "values") for item_id in self.equipment_table.get_children()]
        equipment_text = "\n".join(f"{item} x{quantity}" for item, quantity in rows)
        self.current_character["equipment"] = equipment_text
        if hasattr(self, "sheet_equipment_text") and self.sheet_equipment_text.winfo_exists():
            self.sheet_equipment_text.delete("1.0", "end")
            self.sheet_equipment_text.insert("1.0", equipment_text)
        self._refresh_attacks_table()

    def _refresh_attacks_table(self):
        if not hasattr(self, "attacks_table") or not self.attacks_table.winfo_exists():
            return
        for item_id in self.attacks_table.get_children():
            self.attacks_table.delete(item_id)
        attacks = self.database.weapon_attacks_for_equipment(
            self.current_character.get("equipment", ""),
            self.current_character.get("scores", {}),
            self.current_character.get("level", 1),
        )
        for attack in attacks:
            self.attacks_table.insert("", "end", values=(attack["name"], attack["attack_roll"], attack["damage_roll"]))

    def refresh_features(self):
        if not hasattr(self, "features_text") or not self.features_text.winfo_exists():
            return
        try:
            level = int(self.sheet_level.get())
        except (ValueError, tk.TclError):
            return
        features = self.database.features_for_selection(
            self.sheet_species.get(),
            self.sheet_class.get(),
            level,
            self.database.subrace_id_for_selection(self.sheet_species.get(), self.sheet_subrace.get()),
            self.database.subclass_id_for_selection(self.sheet_class.get(), self.sheet_subclass.get()),
        )
        self.features_text.configure(state="normal")
        self.features_text.delete("1.0", "end")
        for category, name, required_level, description in features:
            level_text = f"Level {required_level}" if required_level else ""
            self.features_text.insert("end", f"{category}: {name} {level_text}\n", "feature_name")
            self.features_text.insert("end", f"{description}\n\n")
        if not features:
            self.features_text.insert("end", "No unlocked features found.")
        self.features_text.configure(state="disabled")

    @staticmethod
    def _modifier_text(score):
        modifier = (int(score) - 10) // 2
        return f"+{modifier}" if modifier >= 0 else str(modifier)

    def _build_bio(self, parent):
        for title, key in (("Personality & Notes", "notes"),):
            box = ttk.Frame(parent, style="Box.TFrame", padding=14)
            box.pack(fill="both", expand=True, pady=6)
            ttk.Label(box, text=title, style="Heading.TLabel").pack(anchor="w")
            text = tk.Text(box, height=8, bg="#1d222a", fg="#f4f1e8", insertbackground="white", relief="flat", highlightthickness=0)
            text.insert("1.0", self.current_character[key])
            text.pack(fill="both", expand=True, pady=(8, 0))
            setattr(self, f"sheet_{key}_text", text)

    def _build_spells(self, parent):
        self.prepared_spells = {
            line.strip() for line in self.current_character.get("spells", "").splitlines() if line.strip()
        }

        available_box = ttk.Frame(parent, style="Box.TFrame", padding=14)
        available_box.pack(fill="both", expand=True, pady=6)
        ttk.Label(available_box, text="Class Spell List", style="Heading.TLabel").pack(anchor="w")
        self.show_only_prepared_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(available_box, text="Show only prepared spells", variable=self.show_only_prepared_var, command=self.refresh_spell_cards).pack(anchor="w", pady=(6, 0))
        scroll_area = ttk.Frame(available_box, style="Box.TFrame")
        scroll_area.pack(fill="both", expand=True, pady=(8, 0))
        scroll_area.columnconfigure(0, weight=1)
        scroll_area.rowconfigure(0, weight=1)
        self.spell_cards_canvas = tk.Canvas(scroll_area, background="#1d222a", highlightthickness=0)
        self.spell_cards_canvas.grid(row=0, column=0, sticky="nsew")
        spell_scrollbar = ttk.Scrollbar(scroll_area, orient="vertical", command=self.spell_cards_canvas.yview)
        spell_scrollbar.grid(row=0, column=1, sticky="ns")
        self.spell_cards_canvas.configure(yscrollcommand=spell_scrollbar.set)
        self.spell_cards_frame = ttk.Frame(self.spell_cards_canvas, style="Panel.TFrame")
        self.spell_cards_window = self.spell_cards_canvas.create_window((0, 0), window=self.spell_cards_frame, anchor="nw")
        self.spell_cards_frame.bind("<Configure>", lambda _event: self.spell_cards_canvas.configure(scrollregion=self.spell_cards_canvas.bbox("all")))
        self.spell_cards_canvas.bind("<Configure>", lambda event: self.spell_cards_canvas.itemconfigure(self.spell_cards_window, width=event.width))
        self.refresh_spell_cards()

    def refresh_spell_cards(self):
        if not hasattr(self, "spell_cards_frame") or not self.spell_cards_frame.winfo_exists():
            return
        for widget in self.spell_cards_frame.winfo_children():
            widget.destroy()
        self.spell_cards_frame.columnconfigure(0, weight=1, uniform="spell_cards")
        self.spell_cards_frame.columnconfigure(1, weight=1, uniform="spell_cards")
        spells = self.database.spells_for_class(self.sheet_class.get())
        if self.show_only_prepared_var.get():
            spells = [spell for spell in spells if spell[0] in self.prepared_spells]
        if not spells:
            empty_text = "No prepared spells." if self.show_only_prepared_var.get() else "No spells are listed for this class."
            ttk.Label(self.spell_cards_frame, text=empty_text, style="Panel.TLabel").grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=8)
            return
        grid_row = 0
        card_column = 0
        current_level = None
        for spell in spells:
            name, level, school, spell_range, duration, components, description, higher_levels = spell
            if level != current_level:
                if card_column:
                    grid_row += 1
                level_heading = "Cantrips" if level == 0 else f"Level {level} Spells"
                ttk.Label(self.spell_cards_frame, text=level_heading, style="Heading.TLabel").grid(row=grid_row, column=0, columnspan=2, sticky="w", padx=8, pady=(12, 4))
                grid_row += 1
                card_column = 0
                current_level = level
            card = ttk.Frame(self.spell_cards_frame, style="Box.TFrame", padding=12)
            card.grid(row=grid_row, column=card_column, sticky="nsew", padx=6, pady=6)
            card_column += 1
            if card_column == 2:
                grid_row += 1
                card_column = 0
            ttk.Label(card, text=name, style="Heading.TLabel", wraplength=320).pack(anchor="w")
            prepared_var = tk.BooleanVar(value=name in self.prepared_spells)
            ttk.Checkbutton(card, text="Prepared", variable=prepared_var, command=lambda spell_name=name, variable=prepared_var: self._toggle_prepared_spell(spell_name, variable)).pack(anchor="w", pady=(4, 0))
            details = ttk.Frame(card, style="Panel.TFrame")
            details_button = ttk.Button(card, text="Show Details")
            details_button.configure(command=lambda frame=details, button=details_button: self._toggle_spell_details(frame, button))
            details_button.pack(anchor="w", pady=(4, 0))
            level_text = "Cantrip" if level == 0 else f"Level {level}"
            ttk.Label(details, text=f"{level_text} • {school}", style="Panel.TLabel").pack(anchor="w", pady=(8, 0))
            ttk.Label(details, text=f"Range: {spell_range}    Duration: {duration}", style="Panel.TLabel", wraplength=320).pack(anchor="w", pady=(4, 0))
            ttk.Label(details, text=f"Components: {components}", style="Panel.TLabel", wraplength=320).pack(anchor="w", pady=(4, 0))
            ttk.Label(details, text=description or "No description available.", style="Panel.TLabel", wraplength=320, justify="left").pack(anchor="w", pady=(8, 0))
            if higher_levels:
                ttk.Label(details, text=f"At Higher Levels: {higher_levels}", style="Panel.TLabel", wraplength=320, justify="left").pack(anchor="w", pady=(8, 0))

    @staticmethod
    def _toggle_spell_details(details, button):
        if details.winfo_manager():
            details.pack_forget()
            button.configure(text="Show Details")
        else:
            details.pack(fill="x", pady=(4, 0))
            button.configure(text="Hide Details")

    def _toggle_prepared_spell(self, spell_name, variable):
        if variable.get():
            self.prepared_spells.add(spell_name)
        else:
            self.prepared_spells.discard(spell_name)
        self.current_character["spells"] = "\n".join(sorted(self.prepared_spells))
        self.refresh_spell_cards()

    def save_sheet(self):
        c = self.current_character
        self._sync_equipment_from_table()
        c.update({"name": self.sheet_name.get().strip() or "Unnamed Character", "class": self.sheet_class.get(), "subclass": self.sheet_subclass.get(), "level": int(self.sheet_level.get()), "background": self.sheet_background.get(), "player": self.sheet_player.get(), "species": self.sheet_species.get(), "subrace": self.sheet_subrace.get(), "alignment": self.sheet_alignment.get(), "exp": int(self.sheet_exp.get()), "scores": {key: value.get() for key, value in self.sheet_scores.items()}, "personality_traits": self.trait_texts["personality_traits"].get("1.0", "end-1c"), "ideals": self.trait_texts["ideals"].get("1.0", "end-1c"), "bonds": self.trait_texts["bonds"].get("1.0", "end-1c"), "flaws": self.trait_texts["flaws"].get("1.0", "end-1c"), "notes": self.sheet_notes_text.get("1.0", "end-1c"), "equipment": self.sheet_equipment_text.get("1.0", "end-1c"), "spells": "\n".join(sorted(self.prepared_spells)), "combat": {key: value.get() for key, value in self.combat_vars.items()}, "hit_dice_remaining": int(self.hit_dice_remaining_var.get()), "death_saves": {"successes": sum(variable.get() for variable in self.death_save_success_vars), "failures": sum(variable.get() for variable in self.death_save_failure_vars)}, "skills": {key for key, value in self.skill_vars.items() if value.get()}, "saving_throws": {key for key, value in self.save_throw_vars.items() if value.get()}})
        c["other_proficiencies"] = self.database.other_proficiencies_for_selection(c["class"], c["background"])
        if "id" in c:
            try:
                self.database.update_character(c)
            except (Exception,) as error:
                messagebox.showerror("Database error", f"The character was not saved to SQLite.\n\n{error}")
                return
        messagebox.showinfo("Saved", "Character changes saved for this session.")


if __name__ == "__main__":
    CharacterCreator().mainloop()
