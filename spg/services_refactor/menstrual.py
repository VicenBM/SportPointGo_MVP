from datetime import datetime, timedelta

def predict_cycle_phase(last_period_date_str, cycle_length_days=28):
    """
    Predicts the current phase of the menstrual cycle.
    Phases: Follicular, Ovulatory, Luteal, Menstrual.
    """
    if not last_period_date_str:
        return "Unknown"
    
    try:
        last_period = datetime.strptime(last_period_date_str, "%Y-%m-%d")
        today = datetime.now()
        days_since = (today - last_period).days % cycle_length_days
        
        if days_since < 5:
            return "Menstrual"
        elif days_since < 14:
            return "Follicular"
        elif days_since < 17:
            return "Ovulatory"
        else:
            return "Luteal"
    except Exception as e:
        print(f"Cycle prediction error: {e}")
        return "Unknown"

def get_training_recommendation(phase):
    """Returns training intensity recommendations based on cycle phase."""
    recommendations = {
        "Menstrual": "Low intensity - Focus on mobility and recovery.",
        "Follicular": "High intensity - Strength and PR attempts.",
        "Ovulatory": "Peak performance - High intensity, explosive movements.",
        "Luteal": "Moderate intensity - Building endurance, focus on technique.",
        "Unknown": "Standard intensity - Listen to your body."
    }
    return recommendations.get(phase, recommendations["Unknown"])
