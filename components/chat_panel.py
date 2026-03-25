import streamlit as st


def render_chat_panel():
    """Render the chat panel (right column) with streaming RAG responses."""
    # Late import to avoid Pinecone SDK init at module load time
    from services.rag import stream_answer

    # --- Initialize chat_messages in session state (REQ-025) ---
    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    st.markdown('<p style="font-size:1.33rem;font-weight:700;font-family:Prompt,Montserrat,sans-serif;margin-bottom:0.3rem;">แชทกับ AI</p>', unsafe_allow_html=True)

    # --- Dual-mode tabs: Tab 1 = RAG chat, Tab 2 = Custom instruction (REQ-030) ---
    tab_chat, tab_custom = st.tabs(["แชทถาม-ตอบ", "แก้ไขโครงสร้างงานวิจัย"], key="chat_mode_tabs", on_change="rerun")

    with tab_chat:
        # --- Render existing chat history (REQ-024, REQ-025) ---
        for msg in st.session_state.chat_messages:
            if msg["role"] == "user":
                with st.chat_message("user", avatar="🧑"):
                    st.markdown(msg["content"])
            elif msg["role"] == "assistant":
                # Think-tag expander ABOVE the response (per CONTEXT.md decision)
                if msg.get("think"):
                    with st.expander("ความคิด", expanded=False):
                        st.markdown(msg["think"])
                with st.chat_message("assistant", avatar="pic/logo.jpeg"):
                    st.markdown(msg["content"])
                    # Citations below the response
                    if msg.get("citations"):
                        st.markdown("**อ้างอิง:**")
                        for cite in msg["citations"]:
                            st.caption(cite)
                    # Token usage below the response
                    if msg.get("tokens"):
                        st.caption(msg["tokens"])

        # --- Chat input (REQ-017) ---
        user_query = st.chat_input(
            "พิมพ์คำถามที่นี่...",
            disabled=st.session_state.get("chat_generating", False),
        )

        if user_query:
            # Set generating flag to disable input during generation
            st.session_state.chat_generating = True

            # Display user message immediately (REQ-024)
            with st.chat_message("user", avatar="🧑"):
                st.markdown(user_query)

            # Append user message to history
            st.session_state.chat_messages.append({
                "role": "user",
                "content": user_query,
            })

            # --- Stream AI response (REQ-020) ---
            # Get doc_list from session state for RAG retrieval
            doc_list = st.session_state.get("doc_list", [])

            # Call stream_answer — returns (generator, state_dict, citations_list)
            gen, state, citations = stream_answer(user_query, doc_list)

            with st.chat_message("assistant", avatar="pic/logo.jpeg"):
                # st.write_stream() consumes the generator and streams tokens (REQ-020)
                response_text = st.write_stream(gen)

                # AFTER write_stream completes, state is populated
                # Render think-tag content as expander inside the message (REQ-021)
                think_content = state.get("think", "")
                if think_content:
                    with st.expander("ความคิด", expanded=False):
                        st.markdown(think_content)

                # Display citations below the response (REQ-023)
                if citations:
                    st.markdown("**อ้างอิง:**")
                    for cite in citations:
                        st.caption(cite)

                # Display token usage as caption (REQ-022)
                tokens_str = ""
                if state.get("usage"):
                    usage = state["usage"]
                    prompt_tokens = usage.get("prompt_tokens", "—")
                    completion_tokens = usage.get("completion_tokens", "—")
                    tokens_str = f"Tokens: {prompt_tokens} input / {completion_tokens} output"
                    st.caption(tokens_str)
                else:
                    tokens_str = "Tokens: — / —"
                    st.caption(tokens_str)

            # Append assistant message to history (REQ-025)
            st.session_state.chat_messages.append({
                "role": "assistant",
                "content": response_text if isinstance(response_text, str) else str(response_text),
                "citations": citations,
                "think": think_content,
                "tokens": tokens_str,
            })

            # Clear generating flag
            st.session_state.chat_generating = False

    with tab_custom:
        st.markdown("**แก้ไขโครงสร้างงานวิจัย**")
        instruction = st.text_area(
            "พิมพ์คำสั่ง...",
            key="custom_instruction_input",
            height=100,
            placeholder="เช่น: ปรับโทนเสียงให้เป็นทางการ"
        )
        if st.button("ส่งคำสั่ง", key="custom_instruction_submit"):
            content = st.session_state.get("editor_content", "").strip()
            instr = instruction.strip() if instruction else ""
            if not instr:
                st.warning("กรุณาใส่คำสั่งก่อน")
            elif not content:
                st.warning("กรุณาใส่ข้อความในตัวแก้ไขก่อน")
            else:
                query = f"[คำสั่ง]: {instr}\n\n[เนื้อหาปัจจุบัน]:\n{content}"
                doc_list = st.session_state.get("doc_list", [])
                gen, _state, _citations = stream_answer(query, doc_list)
                result = None
                try:
                    with st.spinner("กำลังประมวลผลคำสั่ง..."):
                        # Consume the generator silently — result is displayed as a
                        # confirmation UI inside the editor panel (center column),
                        # not streamed here in the chat column.
                        tokens = []
                        for token in gen:
                            tokens.append(token)
                        result = "".join(tokens)
                except Exception:
                    st.error("เกิดข้อผิดพลาดในการเรียก AI — กรุณาลองใหม่อีกครั้ง")
                if result is not None:
                    # Store result and original content for the confirmation UI in editor_panel.
                    # The editor panel renders the confirm/cancel block below the editor workspace.
                    st.session_state["custom_instruction_ai_result"] = {
                        "text": result,
                        "instruction": instr,
                        "original_content": content,
                    }
                    st.rerun()
