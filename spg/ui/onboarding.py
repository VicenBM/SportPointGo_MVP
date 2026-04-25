import streamlit as st
from spg.ui.components import section_header
from spg.services_refactor.user import add_measurement, update_user_profile

def show_onboarding():
    section_header("Bienvenido a Sport Point Go", "Antes de empezar, necesitamos conocerte un poco mejor.")
    
    if 'onboarding_step' not in st.session_state:
        st.session_state.onboarding_step = 1
        
    if st.session_state.onboarding_step == 1:
        st.markdown("### Paso 1: Cuestionario PAR-Q")
        st.info("El Cuestionario de Aptitud para la Actividad Física (PAR-Q) es esencial para tu seguridad.")
        
        questions = {
            "q1": "¿Te ha dicho alguna vez un médico que tienes una enfermedad cardíaca y que solo debes realizar actividad física recomendada por un médico?",
            "q2": "¿Sientes dolor en el pecho cuando realizas actividad física?",
            "q3": "En el último mes, ¿has tenido dolor en el pecho cuando no estabas realizando actividad física?",
            "q4": "¿Pierdes el equilibrio debido a mareos o pierdes alguna vez el conocimiento?",
            "q5": "¿Tienes algún problema óseo o articular que podría empeorar por un cambio en tu actividad física?",
            "q6": "¿Te receta tu médico actualmente fármacos para la presión arterial o una enfermedad cardíaca?",
            "q7": "¿Conoces alguna otra razón por la que no debas realizar actividad física?"
        }
        
        parq_results = {}
        for key, q in questions.items():
            parq_results[key] = st.radio(q, ["No", "Sí"], index=0, key=f"parq_{key}")
            
        if st.button("Siguiente"):
            st.session_state.parq_data = parq_results
            st.session_state.onboarding_step = 2
            st.rerun()

    elif st.session_state.onboarding_step == 2:
        st.markdown("### Paso 2: Tu Perfil Físico")
        
        col1, col2 = st.columns(2)
        with col1:
            weight = st.number_input("Peso (kg)", min_value=30.0, max_value=250.0, value=70.0)
            height = st.number_input("Altura (cm)", min_value=100.0, max_value=250.0, value=170.0)
        with col2:
            gender = st.selectbox("Género", ["Femenino", "Masculino", "Otro"])
            goal = st.selectbox("Tu objetivo principal", ["Perder grasa", "Ganar músculo", "Salud general", "Rendimiento deportivo"])
            
        if st.button("Finalizar Registro"):
            physical_data = {
                "weight": weight,
                "height": height,
                "gender": gender
            }
            # Save to DB
            success = update_user_profile(
                st.session_state.user['id'],
                physical_data=physical_data,
                goal=goal,
                parq_data=st.session_state.parq_data
            )
            
            if success:
                measurement_result = add_measurement(st.session_state.user['id'], weight)
                if measurement_result:
                    st.success("¡Perfil completado correctamente!")
                    # Update session user data
                    st.session_state.user['parq_data'] = st.session_state.parq_data
                    st.session_state.user['physical_data'] = physical_data
                    st.session_state.user['goal'] = goal
                    st.rerun()
                else:
                    st.error(f"Se guardó el perfil, pero falló la medición inicial: {measurement_result.message}")
            else:
                st.error(success.message)
