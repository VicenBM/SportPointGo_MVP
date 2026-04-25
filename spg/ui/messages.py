from datetime import datetime
from html import escape

import streamlit as st

from spg.services_refactor.messaging import (
    get_conversations,
    get_messages,
    get_unread_message_count,
    mark_read,
    send_message,
)
from spg.services_refactor.user import get_client_coaches, get_coach_clients
from spg.ui.components import empty_state, info_pill, render_metric_cards, render_page_header, render_user_avatar
from spg.ui.iconography import streamlit_icon


def _get_available_contacts(user_id):
    role = st.session_state.role
    if role in ["coach", "admin"]:
        return get_coach_clients(user_id)
    return get_client_coaches(user_id)


def _set_active_conversation(contact_id, contact_name):
    st.session_state.active_conversation = contact_id
    st.session_state.active_conv_name = contact_name


def _format_message_timestamp(value):
    if not value:
        return "Sin actividad"
    raw_value = str(value).replace(" ", "T")
    try:
        timestamp = datetime.fromisoformat(raw_value)
    except ValueError:
        return str(value)[:16]
    return timestamp.strftime("%d/%m %H:%M")


def _contact_matches(contact, search_term, unread_only):
    haystack = " ".join(
        [
            str(contact.get("full_name") or ""),
            str(contact.get("email") or ""),
            str(contact.get("goal") or ""),
            str(contact.get("last_message_preview") or ""),
        ]
    ).lower()
    if search_term and search_term not in haystack:
        return False
    if unread_only and not (contact.get("unread_count") or contact.get("unread_messages") or contact.get("unread")):
        return False
    return True


def _render_conversation_card(contact, *, user_id, action_label, action_key, is_active=False):
    unread_count = contact.get("unread_count")
    if unread_count is None:
        unread_count = contact.get("unread_messages") or 0

    with st.container(border=True):
        meta_col1, meta_col2, meta_col3 = st.columns([0.65, 3.1, 1.1])
        with meta_col1:
            render_user_avatar(contact, size=50)
        with meta_col2:
            name = contact["full_name"]
            if is_active:
                name = f"{name} · activa"
            st.markdown(f"**{name}**")
            st.caption(contact.get("last_message_preview") or contact.get("email") or "Sin mensajes todavía.")
        with meta_col3:
            if unread_count:
                info_pill("Sin leer", unread_count, tone="highlight")
            st.caption(_format_message_timestamp(contact.get("last_message_at")))

        if st.button(action_label, key=action_key, width="stretch", icon=streamlit_icon("forum")):
            _set_active_conversation(contact["id"], contact["full_name"])
            if contact.get("last_message_at"):
                mark_read(contact["id"], user_id)
            st.rerun()


def show_messages_page(user_id):
    render_page_header("Mensajes", "Comunicación directa con tu entrenador o clientes", icon="forum")
    conversations = get_conversations(user_id)
    contacts = _get_available_contacts(user_id)

    available_contacts = {contact["id"]: contact for contact in contacts}
    for conversation in conversations:
        merged = dict(available_contacts.get(conversation["id"], {}))
        merged.update(conversation)
        available_contacts[conversation["id"]] = merged
    conversation_items = [available_contacts[conversation["id"]] for conversation in conversations]

    if not available_contacts:
        if st.session_state.role in ["coach", "admin"]:
            st.info("No tienes clientes vinculados todavía. Vincula uno desde la página de clientes.")
        else:
            st.info("No tienes entrenadores vinculados todavía.")
        return

    unread_total = get_unread_message_count(user_id)
    render_metric_cards(
        [
            {"label": "Conversaciones", "value": len(conversations), "color": "#c0e22a", "icon": "forum"},
            {"label": "Sin leer", "value": unread_total, "color": "#1af0a0", "icon": "mail"},
            {"label": "Contactos disponibles", "value": len(available_contacts), "color": "#6fe3ff", "icon": "group"},
        ],
        wrap_at=3,
    )

    filter_col1, filter_col2 = st.columns([3, 1])
    search_term = filter_col1.text_input(
        "Buscar conversación o contacto",
        placeholder="Nombre, email, objetivo o último mensaje",
        key=f"messages_search_{user_id}",
    ).strip().lower()
    unread_only = filter_col2.toggle("Solo no leídos", key=f"messages_unread_only_{user_id}")

    conversation_ids = {conversation["id"] for conversation in conversation_items}
    filtered_conversations = [
        conversation
        for conversation in conversation_items
        if _contact_matches(conversation, search_term, unread_only)
    ]
    filtered_remaining_contacts = [
        contact
        for contact in available_contacts.values()
        if contact["id"] not in conversation_ids and _contact_matches(contact, search_term, unread_only)
    ]

    col_list, col_chat = st.columns([1.05, 1.95])

    with col_list:
        st.markdown("#### Inbox")
        if not filtered_conversations and not filtered_remaining_contacts:
            empty_state(
                "No hay contactos para ese filtro",
                "Prueba otra búsqueda o desactiva el filtro de no leídos.",
            )
        else:
            if filtered_conversations:
                for conversation in filtered_conversations:
                    _render_conversation_card(
                        conversation,
                        user_id=user_id,
                        action_label="Abrir conversación",
                        action_key=f"conv_{conversation['id']}",
                        is_active=conversation["id"] == st.session_state.get("active_conversation"),
                    )
            else:
                st.caption("No hay conversaciones iniciadas con ese filtro.")

            if filtered_remaining_contacts:
                st.divider()
                st.markdown("#### Contactos sin chat")
                for contact in filtered_remaining_contacts:
                    _render_conversation_card(
                        contact,
                        user_id=user_id,
                        action_label="Iniciar chat",
                        action_key=f"open_chat_{contact['id']}",
                        is_active=contact["id"] == st.session_state.get("active_conversation"),
                    )

    with col_chat:
        if not filtered_conversations and not filtered_remaining_contacts:
            empty_state(
                "Sin conversación visible",
                "Ajusta la búsqueda o vuelve a mostrar todas las conversaciones.",
            )
            return

        visible_contacts = filtered_conversations + filtered_remaining_contacts
        selected_contact = None
        active_id = st.session_state.get("active_conversation")
        visible_contact_ids = {contact["id"] for contact in visible_contacts}
        if active_id in visible_contact_ids:
            selected_contact = available_contacts[active_id]
        elif filtered_conversations:
            selected_contact = filtered_conversations[0]
            _set_active_conversation(selected_contact["id"], selected_contact["full_name"])
        elif filtered_remaining_contacts:
            selected_contact = filtered_remaining_contacts[0]
            _set_active_conversation(selected_contact["id"], selected_contact["full_name"])
        else:
            selected_contact = next(iter(visible_contacts))
            _set_active_conversation(selected_contact["id"], selected_contact["full_name"])

        if selected_contact.get("last_message_at"):
            mark_read(selected_contact["id"], user_id)
        _chat_interface(user_id, selected_contact)


def _chat_interface(user_id, contact):
    other_id = contact["id"]
    other_name = contact["full_name"]
    messages = get_messages(user_id, other_id)

    header_col0, header_col1, header_col2 = st.columns([0.6, 2.4, 2])
    with header_col0:
        render_user_avatar(contact, size=54)
    with header_col1:
        st.markdown(f"#### Chat con {other_name}")
    with header_col2:
        info_pill("Última actividad", _format_message_timestamp(contact.get("last_message_at")), tone="default")
        if contact.get("unread_count"):
            info_pill("Pendientes", contact["unread_count"], tone="highlight")

    if messages:
        st.caption(
            f"{len(messages)} mensajes · "
            f"{'Último enviado por ti' if contact.get('last_message_is_mine') else 'Último recibido'}"
        )
    else:
        st.caption("Todavía no hay mensajes en esta conversación.")

    if not messages:
        empty_state(
            "Conversación vacía",
            "Envía el primer mensaje para empezar a trabajar con este contacto.",
        )
    else:
        chat_html = (
            "<div style='max-height:420px; overflow-y:auto; padding: 10px; "
            "background: rgba(255,255,255,0.045); border-radius: 12px; margin-bottom: 12px;'>"
        )
        for msg in messages:
            is_me = msg["sender_id"] == user_id
            align = "right" if is_me else "left"
            bg = "rgba(192,226,42,0.18)" if is_me else "rgba(255,255,255,0.09)"
            border = "2px solid rgba(192,226,42,0.4)" if is_me else "1px solid rgba(255,255,255,0.1)"
            name = "Tú" if is_me else escape(msg["sender_name"])
            time_str = escape(msg["sent_at"][:16]) if msg["sent_at"] else ""
            content = escape(msg["content"]).replace("\n", "<br>")
            chat_html += f"""
            <div style='text-align:{align}; margin: 8px 0;'>
              <div style='display:inline-block; max-width:78%; background:{bg}; border:{border};
                          border-radius:12px; padding:10px 14px; text-align:left;'>
                <div style='font-size:0.72rem; color:var(--text-soft, rgba(210,220,230,0.72)); margin-bottom:4px;'>{name} · {time_str}</div>
                <div style='font-size:0.95rem; color:var(--text-strong, white);'>{content}</div>
              </div>
            </div>"""
        chat_html += "</div>"
        st.markdown(chat_html, unsafe_allow_html=True)

    with st.form(f"send_msg_{other_id}", clear_on_submit=True):
        text = st.text_area(
            "Mensaje",
            label_visibility="collapsed",
            placeholder="Escribe un mensaje claro, breve y accionable…",
            height=120,
        )
        submit_col1, submit_col2 = st.columns([4, 1])
        submit_col1.caption("Puedes usar varias líneas para dejar contexto o siguientes pasos.")
        if submit_col2.form_submit_button("Enviar", width="stretch", type="primary", icon=streamlit_icon("chat")):
            if text.strip():
                ok, message = send_message(user_id, other_id, text.strip())
                if ok:
                    st.rerun()
                else:
                    st.error(message)
            else:
                st.error("El mensaje no puede estar vacío.")
