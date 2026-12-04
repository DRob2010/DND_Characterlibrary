"""SQLite data layer for the character creator.

Keeping these queries here leaves app.py focused on Tkinter widgets and UI
events. The database schema remains the source of truth for character data.
"""

import sqlite3
from pathlib import Path


class CharacterDatabase:
    def __init__(self, database_path=None):
        database_path = database_path or Path(__file__).with_name("dawson_test.db")
        self.connection = sqlite3.connect(database_path)
        self.connection.row_factory = sqlite3.Row

    def values(self, query):
        return [row[0] for row in self.connection.execute(query).fetchall()]

    def class_hit_die(self, class_name):
        row = self.connection.execute(
            'SELECT hit_dice FROM "class" WHERE class_name = ?',
            (class_name,),
        ).fetchone()
        return row[0] if row else "d8"

    def spells_for_class(self, class_name):
        return self.connection.execute(
            """
            SELECT s.spell_name, s.level, ss.school, s.range, s.duration,
                   s.componets, s.description, s.higher_levels
            FROM spell_list sl
            JOIN spell s ON s.spell_id = sl.spell_id
            JOIN spell_school ss ON ss.spell_school_id = s.spell_school_id
            JOIN "class" c ON c.class_id = sl.class_id
            WHERE c.class_name = ?
            ORDER BY s.level, s.spell_name
            """,
            (class_name,),
        ).fetchall()

    def background_details(self, background_name):
        background_row = self.connection.execute(
            "SELECT background_id FROM background WHERE background_name = ?",
            (background_name,),
        ).fetchone()
        if not background_row:
            return {
                "skills": [],
                "skill_choice_count": 0,
                "tools": [],
                "fixed_languages": [],
                "language_options": [],
                "language_choice_count": 0,
                "equipment_choices": [],
            }

        background_id = background_row[0]
        proficiency_rows = self.connection.execute(
            """
            SELECT s.skill, t.tool_set, l.language_name
            FROM background_profi bp
            LEFT JOIN skills s ON s.skills_id = bp.skills_id
            LEFT JOIN tool t ON t.tool_id = bp.tool_id
            LEFT JOIN languages l ON l.languages_id = bp.languages_id
            WHERE bp.background_id = ?
            """,
            (background_id,),
        ).fetchall()
        skills = [row[0] for row in proficiency_rows if row[0]]
        tools = sorted({row[1] for row in proficiency_rows if row[1]})
        fixed_languages = [row[2] for row in proficiency_rows if row[2] and row[2] != "Choice"]
        language_choice_count = sum(1 for row in proficiency_rows if row[2] == "Choice")
        language_options = self.values(
            "SELECT language_name FROM languages WHERE language_name != 'Choice' ORDER BY language_name"
        )

        choice_rows = self.connection.execute(
            """
            SELECT bec.background_equipment_choice_id, bec.choice_name,
                   bec.choose_count, beo.label, e.equipment_name, ceoi.quantity
            FROM background_equipment_choice bec
            JOIN background_equipment_option beo
              ON beo.background_equipment_choice_id = bec.background_equipment_choice_id
            JOIN background_equipment_choice_option_item ceoi
              ON ceoi.background_equipment_option_id = beo.background_equipment_option_id
            JOIN equipment e ON e.equipment_id = ceoi.equipment_id
            WHERE bec.background_id = ?
            ORDER BY bec.background_equipment_choice_id, beo.background_equipment_option_id
            """,
            (background_id,),
        ).fetchall()
        equipment_choices = []
        choices_by_id = {}
        for row in choice_rows:
            choice_id, choice_name, choose_count, label, equipment_name, quantity = row
            choice = choices_by_id.setdefault(
                choice_id,
                {"name": choice_name, "choose_count": choose_count, "options": []},
            )
            choice["options"].append({"label": label, "equipment": equipment_name, "quantity": quantity})
        equipment_choices.extend(choices_by_id.values())

        return {
            "skills": skills,
            "tools": tools,
            "fixed_languages": fixed_languages,
            "language_options": language_options,
            "language_choice_count": language_choice_count,
            "equipment_choices": equipment_choices,
        }

    def class_details(self, class_name):
        class_row = self.connection.execute(
            'SELECT class_id FROM "class" WHERE class_name = ?',
            (class_name,),
        ).fetchone()
        if not class_row:
            return {
                "skills": [],
                "saving_throws": [],
                "tools": [],
                "weapons": [],
                "armor": [],
                "fixed_languages": [],
                "language_options": [],
                "language_choice_count": 0,
                "equipment_choices": [],
            }

        class_id = class_row[0]
        skill_choice_count = self.connection.execute(
            'SELECT skills_number FROM "class" WHERE class_id = ?',
            (class_id,),
        ).fetchone()[0]
        proficiency_rows = self.connection.execute(
            """
            SELECT s.skill, st.saving_throw_name, t.tool_set,
                   ew.equipment_name, ea.equipment_name, l.language_name
            FROM class_prof cp
            JOIN class_features cf ON cf.features_id = cp.features_id
            LEFT JOIN skills s ON s.skills_id = cp.skills_id
            LEFT JOIN saving_throws st ON st.saving_throws_id = cp.saving_throws_id
            LEFT JOIN tool t ON t.tool_id = cp.tool_id
            LEFT JOIN weapon w ON w.weapon_id = cp.weapon_id
            LEFT JOIN armor ar ON ar.armor_id = cp.armor_id
            LEFT JOIN equipment ew ON ew.equipment_id = w.equipment_id
            LEFT JOIN equipment ea ON ea.equipment_id = ar.equipment_id
            LEFT JOIN languages l ON l.languages_id = cp.languages_id
            WHERE cf.class_id = ?
            """,
            (class_id,),
        ).fetchall()
        skills = sorted({row[0] for row in proficiency_rows if row[0]})
        saving_throws = sorted({row[1] for row in proficiency_rows if row[1]})
        tools = sorted({row[2] for row in proficiency_rows if row[2]})
        weapons = sorted({row[3] for row in proficiency_rows if row[3]})
        armor = sorted({row[4] for row in proficiency_rows if row[4]})
        fixed_languages = sorted({row[5] for row in proficiency_rows if row[5] and row[5] != "Choice"})
        language_choice_count = sum(1 for row in proficiency_rows if row[5] == "Choice")
        language_options = self.values(
            "SELECT language_name FROM languages WHERE language_name != 'Choice' ORDER BY language_name"
        )

        choice_rows = self.connection.execute(
            """
            SELECT cec.class_equipment_choice_id, cec.choice_name,
                   cec.choose_count, ceo.label, e.equipment_name, item.quantity
            FROM class_equipment_choice cec
            JOIN class_equipment_option ceo
              ON ceo.class_equipment_choice_id = cec.class_equipment_choice_id
            JOIN class_equipment_choice_option_item item
              ON item.class_equipment_option_id = ceo.class_equipment_option_id
            JOIN equipment e ON e.equipment_id = item.equipment_id
            WHERE cec.class_id = ?
            ORDER BY cec.class_equipment_choice_id, ceo.class_equipment_option_id
            """,
            (class_id,),
        ).fetchall()
        choices_by_id = {}
        for row in choice_rows:
            choice_id, choice_name, choose_count, label, equipment_name, quantity = row
            choice = choices_by_id.setdefault(
                choice_id,
                {"name": choice_name, "choose_count": choose_count, "options": []},
            )
            choice["options"].append({"label": label, "equipment": equipment_name, "quantity": quantity})

        return {
            "skills": skills,
            "skill_choice_count": skill_choice_count,
            "saving_throws": saving_throws,
            "tools": tools,
            "weapons": weapons,
            "armor": armor,
            "fixed_languages": fixed_languages,
            "language_options": language_options,
            "language_choice_count": language_choice_count,
            "equipment_choices": list(choices_by_id.values()),
        }

    def other_proficiencies_for_selection(self, class_name, background_name, selected_languages=()):
        class_details = self.class_details(class_name)
        background_details = self.background_details(background_name)
        proficiencies = []
        for label, values in (
            ("Weapons", class_details["weapons"]),
            ("Armor", class_details["armor"]),
            ("Tools", class_details["tools"] + background_details.get("tools", [])),
        ):
            if values:
                proficiencies.append(f"{label}: {', '.join(sorted(set(values)))}")
        languages = class_details["fixed_languages"] + background_details["fixed_languages"] + list(selected_languages)
        if languages:
            proficiencies.append(f"Languages: {', '.join(dict.fromkeys(languages))}")
        return proficiencies

    def other_proficiencies_for_character(self, character_id):
        row = self.connection.execute(
            """
            SELECT cl.class_name, b.background_name
            FROM player_character pc
            LEFT JOIN character_class cc ON cc.player_character_id = pc.player_character_id
            LEFT JOIN "class" cl ON cl.class_id = cc.class_id
            LEFT JOIN background b ON b.background_id = pc.background_id
            WHERE pc.player_character_id = ?
            """,
            (character_id,),
        ).fetchone()
        if not row:
            return []
        selected_languages = [item[0] for item in self.connection.execute(
            """
            SELECT l.language_name
            FROM character_languages cl
            JOIN languages l ON l.languages_id = cl.languages_id
            WHERE cl.player_character_id = ?
            ORDER BY l.language_name
            """,
            (character_id,),
        )]
        return self.other_proficiencies_for_selection(row[0] or "", row[1] or "", selected_languages)

    def weapon_attacks_for_equipment(self, equipment_text, scores, level):
        equipment_names = []
        for line in (equipment_text or "").splitlines():
            item = line.rsplit(" x", 1)[0].strip()
            if item:
                equipment_names.append(item)
        if not equipment_names:
            return []

        rows = self.connection.execute(
            """
            SELECT e.equipment_name, w.number_of_dice, w.dice_type,
                   w.damage_type, group_concat(p.property_name, ',')
            FROM weapon w
            JOIN equipment e ON e.equipment_id = w.equipment_id
            LEFT JOIN weapon_property wp ON wp.weapon_id = w.weapon_id
            LEFT JOIN property p ON p.property_id = wp.property_id
            WHERE e.equipment_name IN ({})
            GROUP BY w.weapon_id, e.equipment_name, w.number_of_dice, w.dice_type, w.damage_type
            ORDER BY e.equipment_name
            """.format(",".join("?" for _ in equipment_names)),
            equipment_names,
        ).fetchall()
        strength_modifier = (int(scores.get("Strength", 10)) - 10) // 2
        dexterity_modifier = (int(scores.get("Dexterity", 10)) - 10) // 2
        proficiency_bonus = 2 + max(0, (int(level) - 1) // 4)
        attacks = []
        for name, number_of_dice, dice_type, damage_type, properties in rows:
            properties = set((properties or "").split(","))
            if "Finesse" in properties:
                ability_modifier = max(strength_modifier, dexterity_modifier)
            elif "Ammunition" in properties:
                ability_modifier = dexterity_modifier
            else:
                ability_modifier = strength_modifier
            attack_bonus = proficiency_bonus + ability_modifier
            sign = "+" if ability_modifier >= 0 else "-"
            attacks.append({
                "name": name,
                "attack_roll": f"d20 {'+' if attack_bonus >= 0 else '-'} {abs(attack_bonus)}",
                "damage_roll": f"{number_of_dice}{dice_type} {sign} {abs(ability_modifier)} ({damage_type})",
            })
        return attacks

    def load_characters(self):
        query = """
            SELECT pc.player_character_id, pc.character_name, pc.experience,
                   pc.race_id, pc.subrace_id, pc.background_id, pc.alignment_id,
                   r.race_name, sr.subrace_name, b.background_name,
                   a.first_alignment, a.second_alignment,
                   cc.character_class_id, cc.class_id, cc.subclass_id, cc.level, cl.class_name, sc.subclass_name,
                   cs.strength, cs.dexterity, cs.constitution,
                   cs.intelligence, cs.wisdom, cs.charisma,
                   cst.armor_class, cst.initiative, cst.speed,
                   cst.max_hit_points, cst.current_hit_points, cst.temp_hit_points
            FROM player_character pc
            LEFT JOIN race r ON r.race_id = pc.race_id
            LEFT JOIN subrace sr ON sr.subrace_id = pc.subrace_id
            LEFT JOIN background b ON b.background_id = pc.background_id
            LEFT JOIN alignment a ON a.alignment_id = pc.alignment_id
            LEFT JOIN character_class cc ON cc.player_character_id = pc.player_character_id
            LEFT JOIN "class" cl ON cl.class_id = cc.class_id
            LEFT JOIN subclass sc ON sc.subclass_id = cc.subclass_id
            LEFT JOIN character_stats cs ON cs.player_character_id = pc.player_character_id
            LEFT JOIN character_combat_stats cst ON cst.player_character_id = pc.player_character_id
            ORDER BY pc.player_character_id
        """
        characters = []
        for row in self.connection.execute(query):
            alignment = " / ".join(str(value) for value in (row["first_alignment"], row["second_alignment"]) if value)
            character = {
                "id": row["player_character_id"], "name": row["character_name"] or "Unnamed Character",
                "species": row["race_name"] or "", "race_id": row["race_id"], "subrace": row["subrace_name"] or "", "subrace_id": row["subrace_id"],
                "class": row["class_name"] or "", "class_id": row["class_id"],
                "character_class_id": row["character_class_id"], "subclass": row["subclass_name"] or "", "subclass_id": row["subclass_id"], "background": row["background_name"] or "",
                "background_id": row["background_id"], "alignment": alignment,
                "alignment_id": row["alignment_id"], "level": row["level"] or 1,
                "player": "", "exp": row["experience"] or 0,
                "scores": {key: row[column] or 0 for key, column in (("Strength", "strength"), ("Dexterity", "dexterity"), ("Constitution", "constitution"), ("Intelligence", "intelligence"), ("Wisdom", "wisdom"), ("Charisma", "charisma"))},
                "combat": {"Armor Class": row["armor_class"] or 0, "Initiative": row["initiative"] or 0, "Speed": row["speed"] or 0, "Hit Points": row["current_hit_points"] or 0, "Max Hit Points": row["max_hit_points"] or 0, "Temporary Hit Points": row["temp_hit_points"] or 0},
                "skills": set(), "saving_throws": set(), "equipment": "", "spells": "", "notes": "",
            }
            character["skills"] = {item[0] for item in self.connection.execute("SELECT s.skill FROM character_skill_proficiency csp JOIN skills s ON s.skills_id = csp.skills_id WHERE csp.player_character_id = ?", (character["id"],))}
            character["saving_throws"] = {item[0] for item in self.connection.execute("SELECT st.saving_throw_name FROM character_saving_throwl_proficiency cstp JOIN saving_throws st ON st.saving_throws_id = cstp.saving_throws_id WHERE cstp.player_character_id = ?", (character["id"],))}
            character["spells"] = "\n".join(item[0] for item in self.connection.execute("SELECT s.spell_name FROM character_spells cs JOIN spell s ON s.spell_id = cs.spell_id JOIN character_class cc ON cc.character_class_id = cs.character_class_id WHERE cc.player_character_id = ? ORDER BY s.level, s.spell_name", (character["id"],)))
            equipment = self.connection.execute("SELECT e.equipment_name, ce.quantity FROM character_equipment ce JOIN equipment e ON e.equipment_id = ce.equipment_id WHERE ce.player_character_id = ? ORDER BY e.equipment_name", (character["id"],))
            character["equipment"] = "\n".join(f"{item['equipment_name']} x{item['quantity']}" for item in equipment)
            feature_rows = self.connection.execute("""
                SELECT 1 AS feature_order, 'Race' AS category, rt.trait_name AS feature_name, 0 AS level_requirement, rt.trait_description AS description
                FROM race_traits rtr
                JOIN racial_traits rt ON rt.racial_traits_id = rtr.racial_traits_id
                WHERE rtr.race_id = ?
                UNION ALL
                SELECT 2, 'Subrace', rt.trait_name, 0, rt.trait_description
                FROM subrace_traits srtr
                JOIN racial_traits rt ON rt.racial_traits_id = srtr.racial_traits_id
                WHERE srtr.subrace_id = ?
                UNION ALL
                SELECT 3, 'Class', f.feature_name, f.level_requirement, f.features_description
                FROM class_features cf
                JOIN features f ON f.features_id = cf.features_id
                WHERE cf.class_id = ? AND f.level_requirement <= ?
                UNION ALL
                SELECT 4, 'Subclass', f.feature_name, f.level_requirement, f.features_description
                FROM subclass_features sf
                JOIN features f ON f.features_id = sf.features_id
                WHERE sf.subclass_id = ? AND f.level_requirement <= ?
                ORDER BY feature_order, level_requirement, feature_name
            """, (character["race_id"], character["subrace_id"], character["class_id"], character["level"], character["subclass_id"], character["level"])).fetchall()
            character["features"] = [(item["category"], item["feature_name"], item["level_requirement"], item["description"] or item["feature_name"]) for item in feature_rows]
            characters.append(character)
        return characters

    def update_character(self, character):
        race_id = self.connection.execute("SELECT race_id FROM race WHERE race_name = ?", (character["species"],)).fetchone()[0]
        subrace_row = self.connection.execute("SELECT subrace_id FROM subrace WHERE subrace_name = ? AND race_id = ?", (character.get("subrace", ""), race_id)).fetchone()
        background_row = self.connection.execute("SELECT background_id FROM background WHERE background_name = ?", (character["background"],)).fetchone()
        background_id = background_row[0] if background_row else None
        class_id = self.connection.execute('SELECT class_id FROM "class" WHERE class_name = ?', (character["class"],)).fetchone()[0]
        subclass_row = self.connection.execute("SELECT subclass_id FROM subclass WHERE subclass_name = ? AND class_id = ?", (character.get("subclass", ""), class_id)).fetchone()
        character_id = character["id"]
        self.connection.execute("UPDATE player_character SET character_name = ?, race_id = ?, subrace_id = ?, background_id = ?, experience = ? WHERE player_character_id = ?", (character["name"], race_id, subrace_row[0] if subrace_row else None, background_id, character["exp"], character_id))
        self.connection.execute("UPDATE character_stats SET strength = ?, dexterity = ?, constitution = ?, intelligence = ?, wisdom = ?, charisma = ? WHERE player_character_id = ?", tuple(character["scores"][key] for key in ("Strength", "Dexterity", "Constitution", "Intelligence", "Wisdom", "Charisma")) + (character_id,))
        self.connection.execute("UPDATE character_class SET class_id = ?, subclass_id = ?, level = ? WHERE player_character_id = ?", (class_id, subclass_row[0] if subclass_row else None, character["level"], character_id))
        combat = character["combat"]
        self.connection.execute("UPDATE character_combat_stats SET armor_class = ?, initiative = ?, speed = ?, max_hit_points = ?, current_hit_points = ?, temp_hit_points = ? WHERE player_character_id = ?", (combat["Armor Class"], combat["Initiative"], combat["Speed"], combat.get("Max Hit Points", 0), combat["Hit Points"], combat.get("Temporary Hit Points", 0), character_id))
        self.connection.execute("DELETE FROM character_skill_proficiency WHERE player_character_id = ?", (character_id,))
        for skill in character["skills"]:
            skill_id = self.connection.execute("SELECT skills_id FROM skills WHERE skill = ?", (skill,)).fetchone()
            if skill_id:
                self.connection.execute("INSERT INTO character_skill_proficiency (player_character_id, skills_id, proficiency_level) VALUES (?, ?, ?)", (character_id, skill_id[0], 1))
        self.connection.execute("DELETE FROM character_saving_throwl_proficiency WHERE player_character_id = ?", (character_id,))
        for saving_throw in character["saving_throws"]:
            saving_id = self.connection.execute("SELECT saving_throws_id FROM saving_throws WHERE saving_throw_name = ?", (saving_throw,)).fetchone()
            if saving_id:
                self.connection.execute("INSERT INTO character_saving_throwl_proficiency (player_character_id, saving_throws_id) VALUES (?, ?)", (character_id, saving_id[0]))
        self.connection.commit()

    def subraces_for_race(self, race_name):
        return [row[0] for row in self.connection.execute("SELECT sr.subrace_name FROM subrace sr JOIN race r ON r.race_id = sr.race_id WHERE r.race_name = ? ORDER BY sr.subrace_name", (race_name,))]

    def subclasses_for_class(self, class_name):
        return [row[0] for row in self.connection.execute('SELECT sc.subclass_name FROM subclass sc JOIN "class" c ON c.class_id = sc.class_id WHERE c.class_name = ? ORDER BY sc.subclass_name', (class_name,))]

    def subrace_id_for_selection(self, race_name, subrace_name):
        row = self.connection.execute("SELECT sr.subrace_id FROM subrace sr JOIN race r ON r.race_id = sr.race_id WHERE r.race_name = ? AND sr.subrace_name = ?", (race_name, subrace_name)).fetchone()
        return row[0] if row else None

    def subclass_id_for_selection(self, class_name, subclass_name):
        row = self.connection.execute('SELECT sc.subclass_id FROM subclass sc JOIN "class" c ON c.class_id = sc.class_id WHERE c.class_name = ? AND sc.subclass_name = ?', (class_name, subclass_name)).fetchone()
        return row[0] if row else None

    def features_for_selection(self, race_name, class_name, level, subrace_id=None, subclass_id=None):
        race_row = self.connection.execute("SELECT race_id FROM race WHERE race_name = ?", (race_name,)).fetchone()
        class_row = self.connection.execute('SELECT class_id FROM "class" WHERE class_name = ?', (class_name,)).fetchone()
        if not race_row or not class_row:
            return []

        race_id = race_row[0]
        class_id = class_row[0]
        feature_rows = self.connection.execute("""
            SELECT 1 AS feature_order, 'Race' AS category, rt.trait_name AS feature_name, 0 AS level_requirement, rt.trait_description AS description
            FROM race_traits rtr
            JOIN racial_traits rt ON rt.racial_traits_id = rtr.racial_traits_id
            WHERE rtr.race_id = ?
            UNION ALL
            SELECT 2, 'Subrace', rt.trait_name, 0, rt.trait_description
            FROM subrace_traits srtr
            JOIN racial_traits rt ON rt.racial_traits_id = srtr.racial_traits_id
            JOIN subrace sr ON sr.subrace_id = srtr.subrace_id
            WHERE srtr.subrace_id = ? AND sr.race_id = ?
            UNION ALL
                SELECT 3, 'Class', f.feature_name, f.level_requirement, f.features_description
                FROM class_features cf
                JOIN features f ON f.features_id = cf.features_id
                WHERE cf.class_id = ? AND f.level_requirement <= ?
            UNION ALL
                SELECT 4, 'Subclass', f.feature_name, f.level_requirement, f.features_description
            FROM subclass_features sf
                JOIN features f ON f.features_id = sf.features_id
                JOIN subclass sc ON sc.subclass_id = sf.subclass_id
                WHERE sc.class_id = ? AND sf.subclass_id = ? AND f.level_requirement <= ?
            ORDER BY feature_order, level_requirement, feature_name
        """, (race_id, subrace_id, race_id, class_id, level, class_id, subclass_id or -1, level)).fetchall()
        return [(row["category"], row["feature_name"], row["level_requirement"], row["description"] or row["feature_name"]) for row in feature_rows]

    def close(self):
        self.connection.close()
