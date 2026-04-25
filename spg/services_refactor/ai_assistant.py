def generate_workout_plan(goal, physical_data, menstrual_phase=None):
    """
    Generates a personalized workout plan based on goal, physical data, 
    and optionally the menstrual cycle phase.
    """
    # Base templates
    templates = {
        "Ganar músculo": [
            {"ex": "Sentadillas", "sets": "4x8", "int": "Alta"},
            {"ex": "Press Banca", "sets": "4x8", "int": "Alta"},
            {"ex": "Remo con Barra", "sets": "3x10", "int": "Media-Alta"},
            {"ex": "Press Militar", "sets": "3x10", "int": "Media"}
        ],
        "Perder grasa": [
            {"ex": "Zancadas", "sets": "3x15", "int": "Media"},
            {"ex": "Burpees", "sets": "3x12", "int": "Alta"},
            {"ex": "Flexiones", "sets": "3xMax", "int": "Media"},
            {"ex": "Plancha", "sets": "3x45s", "int": "Baja"}
        ],
        "Salud general": [
            {"ex": "Caminar/Trote", "sets": "20 min", "int": "Baja"},
            {"ex": "Puente Glúteo", "sets": "3x15", "int": "Baja"},
            {"ex": "Peso Muerto Rumano", "sets": "3x12", "int": "Media"},
            {"ex": "Movilidad Espalda", "sets": "5 min", "int": "Baja"}
        ]
    }
    
    plan = templates.get(goal, templates["Salud general"])
    
    # Adjust based on menstrual phase if provided
    if menstrual_phase == "Luteal":
        # Reduce volume or intensity slightly
        for item in plan:
            if "Alta" in item["int"]: item["int"] = "Media"
    elif menstrual_phase == "Menstrual":
        # Focus on low intensity
        plan = [{"ex": "Yoga / Estiramientos", "sets": "30 min", "int": "Baja"}]
        
    return plan

def format_workout_markdown(plan):
    md = "### Tu Rutina Personalizada\n\n"
    for item in plan:
        md += f"- **{item['ex']}**: {item['sets']} (Intensidad: {item['int']})\n"
    return md
