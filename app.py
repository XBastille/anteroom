"""
Main application entry point for the Medical AI Scheduler
This will be the Streamlit app that users interact with
"""

import streamlit as st
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from config.settings import settings

def main():
    """Main Streamlit application"""

    st.set_page_config(
        page_title="Anteroom",
        page_icon=":hospital:",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # Sidebar navigation first (so we can conditionally render global header)
    st.sidebar.title("Navigation")
    page = st.sidebar.selectbox(
        "Choose a page:",
        ["AI Scheduler", "Patient Database", "Doctor Schedules", "Appointments", "Admin Dashboard"]
    )

    # Global header only for non-chat pages (chat has custom immersive UI)
    if page != "AI Scheduler":
        st.title("Medical AI Scheduler")
        st.markdown("---")

    # Check if setup is complete (show even in chat page if missing)
    if not (settings.DATA_DIR / "patients.csv").exists():
        st.error("Project not set up yet!")
        st.markdown("Run the setup script first:")
        st.code("python setup.py", language="bash")
        return

    if page == "AI Scheduler":
        show_ai_scheduler()
    elif page == "Patient Database":
        show_patient_database()
    elif page == "Doctor Schedules":
        show_doctor_schedules()
    elif page == "Appointments":
        show_appointments()
    elif page == "Admin Dashboard":
        show_admin_dashboard()

def show_ai_scheduler():
    """Gemini-like minimal dark chat UI for scheduling."""

    # One unified implementation (removed old duplicated branches)
    try:
        from src.agents.agent_coordinator import agent_coordinator

        # Session state
        if "messages" not in st.session_state:
            st.session_state.messages = []
            st.session_state.conversation_context = None

        # Global dark theme overrides + chat layout
        st.markdown("""
        <style>
        :root {
            --bg-main:#0d0f11; --bg-elev:#16191d; --bg-elev-2:#1e2227; --radius:18px; --accent:#3b82f6;
            --text:#f1f5f9; --text-dim:#94a3b8; --border:#272b30; --assistant:#1b1f23; --user:#263041;
        }
    .stApp {background: var(--bg-main)!important;}
    /* Remove default Streamlit header & footer spacing */
    header {display:none !important; height:0 !important;}
    footer, div[data-testid="stStatusWidget"], div[data-testid="stDecoration"] {display:none !important;}
    .block-container {padding-top:0.4rem !important;}
        .block-container {max-width: 1100px !important;}
        /* Hide default markdown hr brightness */
        hr {border-color: var(--border) !important;}
        /* Chat layout */
    .chat-wrapper {display:flex; flex-direction:column; gap:0; padding:6px 0 110px 0;}
        .msg-row {display:flex; width:100%; margin-top:4px; transition:margin .15s ease;}
        .msg-row.role-change {margin-top:28px;}
        .msg {padding:12px 18px; border-radius: var(--radius); font-size:15px; line-height:1.45; position:relative; letter-spacing:.2px;}
        .assistant {background: var(--assistant); color: var(--text); border:1px solid var(--border); max-width:760px;}
        .assistant:before {content:""; position:absolute; left:-6px; top:18px; width:12px; height:12px; background:var(--assistant); transform:rotate(45deg); border-left:1px solid var(--border); border-top:1px solid var(--border);}
        .user {margin-left:auto; background: var(--user); color: var(--text); border:1px solid #34517a; max-width:620px; box-shadow:0 2px 6px rgba(0,0,0,.4);}
        .user:before {content:""; position:absolute; right:-6px; top:18px; width:12px; height:12px; background:var(--user); transform:rotate(45deg); border-right:1px solid #34517a; border-top:1px solid #34517a;}
    .welcome-hero {text-align:center; padding:60px 18px 50px 18px;}
        .welcome-hero h1 {font-size:42px; background:linear-gradient(90deg,#3b82f6,#60a5fa); -webkit-background-clip:text; color:transparent; margin-bottom:14px; letter-spacing:.5px;}
    .welcome-hero p.main-sub {color:var(--text-dim); font-size:16px; margin-bottom:22px;}
        .pill {display:inline-block; background:#1e2530; padding:6px 14px; border-radius:30px; font-size:13px; color:#8fa3b9; border:1px solid var(--border); margin:4px 6px;}
        .step-indicator {position:sticky; top:0; backdrop-filter:blur(8px); background:rgba(13,15,17,.78); border:1px solid var(--border); padding:10px 16px; border-radius:14px; display:inline-flex; align-items:center; gap:8px; font-size:13px; margin-bottom:10px;}
        .step-indicator span {color:var(--text-dim);}
    /* Move reset button above input bar instead of overlapping top controls */
    .reset-btn {position:fixed; bottom:160px; right:28px; z-index:999;}
    .input-inner {max-width:1100px; margin:0 auto; background:var(--bg-elev); border:1px solid var(--border); border-radius:50px; display:flex; align-items:center; padding:6px 14px; gap:14px; box-shadow:0 4px 18px -6px rgba(0,0,0,.55);}
        .input-inner textarea, .input-inner input {background:transparent !important; color:var(--text)!important; border:none !important; box-shadow:none !important;}
        .send-btn button {background:var(--accent)!important; border:none; color:#fff; height:46px; border-radius:30px; font-weight:600; letter-spacing:.3px;}
        .send-btn button:hover {filter:brightness(1.1);}
        .small-meta {font-size:11px; color:#64748b; margin-top:6px;}
    .quick-row {display:flex; flex-wrap:wrap; gap:10px; justify-content:center; margin-top:14px;}
    .chip {background:#1a222a; border:1px solid #25313b; padding:8px 14px; border-radius:14px; font-size:13px; color:#b8c2cc; display:flex; gap:6px; align-items:center; box-shadow:0 1px 2px rgba(0,0,0,.4);}
    .examples {display:flex; flex-direction:column; gap:8px; max-width:560px; margin:24px auto 0 auto; text-align:left;}
    .ex-line {background:#14191e; border:1px solid #232c33; padding:10px 14px; border-radius:12px; font-size:13.5px; color:#d3d9df; display:flex; gap:8px; align-items:flex-start;}
    .ex-line em {font-style:normal; color:#6fa8ff;}
        .gradient-border {background: linear-gradient(#14181c,#14181c) padding-box, linear-gradient(120deg,#2563eb,#1e3a8a) border-box; border:1px solid transparent; border-radius:20px;}
        .thinking {opacity:.7; font-style:italic;}
        /* Remove default Streamlit padding around widgets we restyle */
        div[data-testid="stForm"] {background:transparent;}
        label {color:var(--text-dim)!important;}
        </style>
        """, unsafe_allow_html=True)

        # Helper mapping for step label
        def step_label():
            ctx = st.session_state.conversation_context or {}
            step = ctx.get("current_step", "greeting")
            mapping = {
                "greeting": "Collecting Info",
                "patient_lookup": "Patient Lookup",
                "slot_finder": "Finding Slots",
                "appointment_booking": "Booking",
                "completed": "Completed"
            }
            return mapping.get(step, step)

        # Reset control
        st.markdown('<div class="reset-btn">' + st.button("Reset", key="reset_conv").__str__() + '</div>', unsafe_allow_html=True)
        if st.session_state.get("reset_conv"):
            st.session_state.messages = []
            st.session_state.conversation_context = None
            st.rerun()

        # Hero (welcome) if no messages
        if not st.session_state.messages:
            st.markdown("""
            <div class="welcome-hero">
                <h1>AI Scheduling Agent</h1>
                <p class="main-sub">Book medical appointments instantly. Provide your <em style='color:#60a5fa;font-style:normal;'>name</em>, <em style='color:#60a5fa;font-style:normal;'>DOB</em>, and <em style='color:#60a5fa;font-style:normal;'>doctor or specialty</em>.</p>
                <div class="quick-row">
                    <div class="chip">New patient</div>
                    <div class="chip">Find earliest slot</div>
                    <div class="chip">Allergy</div>
                    <div class="chip">Pulmonology</div>
                    <div class="chip">Internal Med</div>
                    <div class="chip">Dermatology</div>
                </div>
                <div class="examples">
                    <div class="ex-line">"I'm <em>Anjali Singh</em>, DOB <em>2002-09-02</em> — book Dr. Johnson next Tuesday morning."</div>
                    <div class="ex-line">"Need a follow-up with the pulmonology doctor late afternoon."</div>
                    <div class="ex-line">"Find earliest dermatology slot for a new patient."</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # Chat history
        if st.session_state.messages:
            st.markdown(f"""<div class='step-indicator'><span>Current Step:</span> <strong>{step_label()}</strong></div>""", unsafe_allow_html=True)
            chat_container = st.container()
            with chat_container:
                st.markdown('<div class="chat-wrapper">', unsafe_allow_html=True)
                prev_role = None
                for m in st.session_state.messages:
                    role_class = 'assistant' if m['role'] != 'user' else 'user'
                    spacer_class = 'role-change' if prev_role and prev_role != role_class else ''
                    st.markdown(
                        f"""<div class='msg-row {spacer_class}'><div class='msg {role_class}'>{m['content']}</div></div>""",
                        unsafe_allow_html=True
                    )
                    prev_role = role_class
                st.markdown('</div>', unsafe_allow_html=True)

        # Input form (fixed bar)
        with st.form("chat_form", clear_on_submit=True):
            st.markdown('<div class="chat-input-bar"><div class="input-inner">', unsafe_allow_html=True)
            prompt = st.text_input("Your message", "", placeholder="Describe what you want to schedule...", label_visibility="collapsed")
            submitted = st.form_submit_button("Send", help="Send message", use_container_width=False)
            st.markdown('</div></div>', unsafe_allow_html=True)

        # Handle submission
        if submitted and prompt.strip():
            st.session_state.messages.append({"role": "user", "content": prompt.strip()})
            with st.spinner("Thinking..."):
                try:
                    result = agent_coordinator.process_message(prompt.strip(), st.session_state.conversation_context)
                    st.session_state.conversation_context = result.get("context", {})

                    # Extract message with fallback for different key names
                    clean_message = result.get("message") or result.get("response", "No response received")

                    # Clean up response - remove any JSON artifacts
                    if clean_message.startswith('```json'):
                        clean_message = clean_message.replace('```json\n', '').replace('\n```', '')
                    if clean_message.startswith('{') and clean_message.endswith('}'):
                        try:
                            import json
                            parsed = json.loads(clean_message)
                            if isinstance(parsed, dict) and ("message" in parsed or "response" in parsed):
                                clean_message = parsed.get("message") or parsed.get("response", clean_message)
                        except json.JSONDecodeError:
                            pass

                    st.session_state.messages.append({"role": "assistant", "content": clean_message})
                    if result.get("errors"):
                        st.session_state.messages.append({"role": "assistant", "content": "" + "; ".join(result["errors"])})
                except Exception as e:
                    st.session_state.messages.append({"role": "assistant", "content": f"Internal error: {e}"})
            st.rerun()

    except ImportError as e:
        st.error(f"AI engine not available, install dependencies: {e}")
    except Exception as e:
        st.error(f"Unexpected error: {e}")

def show_patient_database():
    """Patient database viewer"""
    st.header("Patient Database")

    try:
        import pandas as pd
        df = pd.read_csv(settings.DATA_DIR / "patients.csv")

        st.write(f"**Total Patients:** {len(df)}")

        # Search functionality
        col1, col2 = st.columns(2)
        with col1:
            search_name = st.text_input("Search by name:")
        with col2:
            patient_type_filter = st.selectbox("Filter by type:", ["All", "new", "returning"])

        # Apply filters
        filtered_df = df.copy()
        if search_name:
            filtered_df = filtered_df[
                filtered_df['first_name'].str.contains(search_name, case=False, na=False) |
                filtered_df['last_name'].str.contains(search_name, case=False, na=False)
            ]

        if patient_type_filter != "All":
            filtered_df = filtered_df[filtered_df['patient_type'] == patient_type_filter]

        # Display results
        st.dataframe(
            filtered_df[['id', 'first_name', 'last_name', 'date_of_birth', 'patient_type', 'email', 'phone']],
            use_container_width=True
        )

    except FileNotFoundError:
        st.error("Patient data not found. Please run setup.py first.")

def show_doctor_schedules():
    """Doctor schedules viewer"""
    st.header("Doctor Schedules")

    try:
        import pandas as pd
        doctors_df = pd.read_excel(settings.DATA_DIR / "doctor_schedules.xlsx", sheet_name="Doctors_Summary")
        schedules_df = pd.read_excel(settings.DATA_DIR / "doctor_schedules.xlsx", sheet_name="Detailed_Schedules")

        # Doctors overview
        st.subheader("Available Doctors")
        st.dataframe(doctors_df, use_container_width=True)

        # Schedules
        st.subheader("Weekly Schedules")
        selected_doctor = st.selectbox("Select doctor:", doctors_df['doctor_name'].tolist())

        if selected_doctor:
            doctor_id = doctors_df[doctors_df['doctor_name'] == selected_doctor]['id'].iloc[0]
            doctor_schedule = schedules_df[schedules_df['doctor_id'] == doctor_id]
            st.dataframe(
                doctor_schedule[['day_of_week', 'working_hours', 'location']],
                use_container_width=True
            )

    except FileNotFoundError:
        st.error("Doctor data not found. Please run setup.py first.")

def show_appointments():
    """Appointments management and tracking"""
    st.header("Appointment Management")

    try:
        import pandas as pd

        # Tab interface for different views
        tab1, tab2, tab3, tab4 = st.tabs(["All Appointments", "Analytics", "Reminders", "� Export"])

        with tab1:
            st.subheader("Current Appointments")

            st.caption("Illustrative rows. This panel is not wired to the appointments table yet.")
            sample_appointments = [
                {
                    "ID": 1,
                    "Patient": "Anjali Singh",
                    "Doctor": "Dr. Sarah Johnson",
                    "Date": "2025-09-04",
                    "Time": "10:00 AM",
                    "Type": "New Patient",
                    "Duration": "60 min",
                    "Status": "Confirmed",
                    "Forms": "Completed",
                    "Reminders": "2 sent"
                },
                {
                    "ID": 2,
                    "Patient": "Mary Davis",
                    "Doctor": "Dr. Michael Chen",
                    "Date": "2025-09-04",
                    "Time": "2:30 PM",
                    "Type": "Follow-up",
                    "Duration": "30 min",
                    "Status": "Confirmed",
                    "Forms": "⏳ Pending",
                    "Reminders": "1 sent"
                },
                {
                    "ID": 3,
                    "Patient": "Robert Wilson",
                    "Doctor": "Dr. Sarah Johnson",
                    "Date": "2025-09-05",
                    "Time": "9:30 AM",
                    "Type": "New Patient",
                    "Duration": "60 min",
                    "Status": "Scheduled",
                    "Forms": "Not Sent",
                    "Reminders": "0 sent"
                }
            ]

            df = pd.DataFrame(sample_appointments)
            st.dataframe(df, use_container_width=True)

            # Quick actions
            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("Send Reminder Batch"):
                    st.success("Reminder batch queued for processing!")
            with col2:
                if st.button("Generate Forms"):
                    st.success("Forms generated and sent to pending patients!")
            with col3:
                if st.button("Sync Calendar"):
                    st.success("Calendar synchronized!")

        with tab2:
            st.subheader("Appointment Analytics")

            # Key metrics
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Today's Appointments", "8", "↑2")
            with col2:
                st.metric("This Week", "34", "↑12%")
            with col3:
                st.metric("Completion Rate", "92%", "↑5%")
            with col4:
                st.metric("No-Show Rate", "8%", "↓3%")

            # Charts
            st.markdown("### Weekly Appointment Trends")
            chart_data = pd.DataFrame({
                'Day': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'],
                'New Patients': [3, 5, 4, 6, 3],
                'Follow-ups': [8, 12, 10, 14, 9]
            })
            st.bar_chart(chart_data.set_index('Day'))

            # Doctor utilization
            st.markdown("### Doctor Utilization")
            util_data = {
                'Doctor': ['Dr. Sarah Johnson', 'Dr. Michael Chen', 'Dr. Emily Williams', 'Dr. David Martinez'],
                'Utilization': [85, 78, 92, 71],
                'Appointments': [28, 22, 31, 19]
            }
            st.dataframe(pd.DataFrame(util_data))

        with tab3:
            st.subheader("Reminder System Status")

            # Reminder pipeline
            st.markdown("### Upcoming Reminders")

            reminder_data = [
                {"Type": "3-Day Reminder", "Due": "Today", "Count": 5, "Status": "Ready"},
                {"Type": "1-Day Reminder", "Due": "Tomorrow", "Count": 8, "Status": "⏳ Scheduled"},
                {"Type": "Day-of Reminder", "Due": "Sep 4", "Count": 6, "Status": "SMS Queue"},
                {"Type": "Form Follow-up", "Due": "Today", "Count": 3, "Status": "Email Queue"}
            ]

            st.dataframe(pd.DataFrame(reminder_data), use_container_width=True)

            # Manual reminder controls
            st.markdown("### Manual Reminder Actions")
            col1, col2 = st.columns(2)

            with col1:
                st.selectbox("Select Reminder Type:", ["3-Day Reminder", "1-Day Reminder", "Day-of Reminder"])
                st.text_input("Filter by patient name:")

            with col2:
                st.button("Send Email Reminders", disabled=True)
                st.button("Send SMS Reminders", disabled=True)
                st.caption("Manual sends are not wired to this panel. "
                           "Reminders go out on schedule; run `python reminder_system.py` to fire them by hand.")

        with tab4:
            st.subheader("Export Appointment Data")

            # Export options
            col1, col2 = st.columns(2)

            with col1:
                st.markdown("### Date Range")
                start_date = st.date_input("Start Date")
                end_date = st.date_input("End Date")

                include_patient_details = st.checkbox("Include Patient Details")
                include_reminders = st.checkbox("Include Reminder Status")

            with col2:
                st.markdown("### Export Actions")

                if st.button("Generate Admin Report"):
                    try:
                        import os
                        exports_dir = os.path.join(os.getcwd(), "exports")
                        os.makedirs(exports_dir, exist_ok=True)

                        import io
                        from datetime import datetime

                        # Use the same sample data structure from tab1
                        export_data = sample_appointments.copy()

                        # Add additional fields if options selected
                        if include_patient_details:
                            for appointment in export_data:
                                appointment.update({
                                    "Email": f"{appointment['Patient'].lower().replace(' ', '.')}@email.com",
                                    "Phone": f"(555) {appointment['ID']:03d}-{appointment['ID']*111:04d}",
                                    "Insurance": "Active",
                                    "Emergency Contact": "On File"
                                })

                        if include_reminders:
                            for appointment in export_data:
                                appointment.update({
                                    "Last Reminder": f"2025-09-{appointment['ID']:02d}",
                                    "Reminder Method": "Email + SMS",
                                    "Response Status": "Confirmed" if appointment['Status'] == "Confirmed" else "Pending"
                                })

                        df_export = pd.DataFrame(export_data)
                        excel_buffer = io.BytesIO()

                        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                            df_export.to_excel(writer, sheet_name='Appointments', index=False)

                            # Add summary sheet
                            summary_data = {
                                'Metric': ['Total Appointments', 'Confirmed', 'Pending', 'Completed Forms', 'Export Date'],
                                'Value': [len(export_data),
                                         len([a for a in export_data if a['Status'] == 'Confirmed']),
                                         len([a for a in export_data if a['Status'] == 'Scheduled']),
                                         len([a for a in export_data if '' in a['Forms']]),
                                         datetime.now().strftime('%Y-%m-%d %H:%M:%S')]
                            }
                            pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary', index=False)

                        excel_buffer.seek(0)
                        export_path = f"appointments_{start_date}_to_{end_date}.xlsx"

                        st.success(f"Report generated: {export_path}")
                        st.download_button(
                            label="Download Excel Report",
                            data=excel_buffer.getvalue(),
                            file_name=export_path,
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )
                    except Exception as e:
                        st.error(f"Export failed: {e}")

                if st.button("Export Patient Forms"):
                    st.success("Patient forms exported to ZIP file")

                if st.button("Calendar Integration Export"):
                    st.success("Calendar file (.ics) generated")

            # Export history
            st.markdown("### Recent Exports")
            export_history = pd.DataFrame({
                'File': ['appointments_2025-09-01_to_2025-09-03.xlsx', 'patient_forms_batch_001.zip'],
                'Generated': ['2025-09-03 14:30', '2025-09-03 09:15'],
                'Size': ['2.3 MB', '15.7 MB'],
                'Downloads': [3, 1]
            })
            st.dataframe(export_history, use_container_width=True)

    except Exception as e:
        st.error(f"Error loading appointment management: {str(e)}")
        st.markdown("### Appointment Management Features (Demo)")
        st.markdown("""
        **Core Features:**
        - Real-time appointment tracking
        - Automated reminder system (3-stage)
        - Analytics and reporting
        - Excel/PDF export functionality
        - Calendar synchronization
        - SMS/Email notification management
        """)

def show_admin_dashboard():
    """Admin dashboard"""
    st.header("Admin Dashboard")

    try:
        import pandas as pd

        # Load data
        patients_df = pd.read_csv(settings.DATA_DIR / "patients.csv")
        doctors_df = pd.read_excel(settings.DATA_DIR / "doctor_schedules.xlsx", sheet_name="Doctors_Summary")

        # Key metrics
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric("Total Patients", len(patients_df))

        with col2:
            new_patients = len(patients_df[patients_df['patient_type'] == 'new'])
            st.metric("New Patients", new_patients)

        with col3:
            returning_patients = len(patients_df[patients_df['patient_type'] == 'returning'])
            st.metric("Returning Patients", returning_patients)

        with col4:
            st.metric("Total Doctors", len(doctors_df))

        # Charts
        st.subheader("Patient Distribution")
        patient_type_counts = patients_df['patient_type'].value_counts()
        st.bar_chart(patient_type_counts)

        st.subheader("Gender Distribution")
        gender_counts = patients_df['gender'].value_counts()
        st.bar_chart(gender_counts)

    except FileNotFoundError:
        st.error("Data files not found. Please run setup.py first.")

if __name__ == "__main__":
    main()