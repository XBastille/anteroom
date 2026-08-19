"""
Excel Export Service
Implements Excel export functionality for Phase 3
"""

from typing import Dict, List, Optional
from datetime import datetime, date, timedelta
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Border, Side
from pathlib import Path

from src.services.database import db_service
from src.models.schemas import PatientType

class ExcelExportService:
    """
    Excel Export Service for Medical AI Scheduler
    Implements Phase 3 Excel export functionality using openpyxl
    """

    def __init__(self):
        self.output_dir = Path("exports")
        self.output_dir.mkdir(exist_ok=True)

        # Styling configurations
        self.header_font = Font(bold=True, color="FFFFFF")
        self.header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        self.border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin")
        )

        print(f"Excel Export Service initialized - Output directory: {self.output_dir.absolute()}")

    def export_appointments_report(self,
                                 start_date: date,
                                 end_date: date,
                                 doctor_filter: Optional[str] = None,
                                 patient_type_filter: Optional[PatientType] = None) -> str:
        """
        Export comprehensive appointments report to Excel

        Args:
            start_date: Start date for report
            end_date: End date for report
            doctor_filter: Optional doctor name filter
            patient_type_filter: Optional patient type filter

        Returns:
            Path to the generated Excel file
        """

        try:
            # Generate filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"appointments_report_{start_date}_{end_date}_{timestamp}.xlsx"
            filepath = self.output_dir / filename

            print(f"Generating appointments report: {filename}")

            wb = Workbook()

            # Remove default sheet
            wb.remove(wb.active)

            # 1. Appointments Summary Sheet
            self._create_appointments_summary_sheet(wb, start_date, end_date, doctor_filter, patient_type_filter)

            # 2. Detailed Appointments Sheet
            self._create_detailed_appointments_sheet(wb, start_date, end_date, doctor_filter, patient_type_filter)

            # 3. Doctor Schedule Sheet
            self._create_doctor_schedule_sheet(wb, start_date, end_date)

            # 4. Patient Demographics Sheet
            self._create_patient_demographics_sheet(wb)

            # 5. Revenue Analysis Sheet
            self._create_revenue_analysis_sheet(wb, start_date, end_date)

            # Save workbook
            wb.save(filepath)
            print(f"Excel report generated: {filepath}")

            return str(filepath)

        except Exception as e:
            print(f"Error generating Excel report: {e}")
            import traceback
            traceback.print_exc()
            return ""

    def _create_appointments_summary_sheet(self, wb: Workbook, start_date: date, end_date: date,
                                         doctor_filter: Optional[str], patient_type_filter: Optional[PatientType]):
        """Create appointments summary sheet with key metrics"""

        ws = wb.create_sheet(title="Summary")

        # Title
        ws['A1'] = "Medical AI Scheduler - Appointments Summary"
        ws['A1'].font = Font(size=16, bold=True)
        ws.merge_cells('A1:F1')

        # Date range
        ws['A3'] = f"Report Period: {start_date} to {end_date}"
        ws['A3'].font = Font(bold=True)

        # Collect summary data
        doctors = db_service.get_all_doctors()
        patients = db_service.get_all_patients()

        # Calculate metrics
        total_appointments = 0
        new_patient_appointments = 0
        returning_patient_appointments = 0
        total_duration = 0

        current_date = start_date
        while current_date <= end_date:
            for doctor in doctors:
                appointments = db_service.get_appointments_for_date(doctor.id, current_date)

                for apt in appointments:
                    # Apply filters
                    if doctor_filter and doctor_filter.lower() not in f"{doctor.first_name} {doctor.last_name}".lower():
                        continue
                    if patient_type_filter and apt.appointment_type != patient_type_filter:
                        continue

                    total_appointments += 1
                    total_duration += apt.duration_minutes

                    if apt.appointment_type == PatientType.NEW:
                        new_patient_appointments += 1
                    else:
                        returning_patient_appointments += 1

            current_date += timedelta(days=1)

        # Summary metrics
        metrics_data = [
            ["Metric", "Value"],
            ["Total Appointments", total_appointments],
            ["New Patient Appointments", new_patient_appointments],
            ["Returning Patient Appointments", returning_patient_appointments],
            ["Total Scheduled Hours", f"{total_duration / 60:.1f}"],
            ["Average Appointment Duration", f"{total_duration / total_appointments if total_appointments > 0 else 0:.0f} minutes"],
            ["Total Doctors", len(doctors)],
            ["Total Registered Patients", len(patients)],
            ["Report Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
        ]

        # Write metrics
        for row, (metric, value) in enumerate(metrics_data, start=5):
            ws[f'A{row}'] = metric
            ws[f'B{row}'] = value

            if row == 5:
                ws[f'A{row}'].font = self.header_font
                ws[f'A{row}'].fill = self.header_fill
                ws[f'B{row}'].font = self.header_font
                ws[f'B{row}'].fill = self.header_fill

        # Format columns
        ws.column_dimensions['A'].width = 25
        ws.column_dimensions['B'].width = 15

    def _create_detailed_appointments_sheet(self, wb: Workbook, start_date: date, end_date: date,
                                          doctor_filter: Optional[str], patient_type_filter: Optional[PatientType]):
        """Create detailed appointments listing sheet"""

        ws = wb.create_sheet(title="Detailed Appointments")

        # Headers
        headers = [
            "Date", "Time", "Doctor", "Specialty", "Location", "Patient Type",
            "Duration (min)", "Status", "Patient Name", "Insurance", "Created Date"
        ]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border

        # Collect appointment data
        appointments_data = []
        doctors = db_service.get_all_doctors()
        patients = {p.id: p for p in db_service.get_all_patients()}

        current_date = start_date
        while current_date <= end_date:
            for doctor in doctors:
                appointments = db_service.get_appointments_for_date(doctor.id, current_date)

                for apt in appointments:
                    # Apply filters
                    if doctor_filter and doctor_filter.lower() not in f"{doctor.first_name} {doctor.last_name}".lower():
                        continue
                    if patient_type_filter and apt.appointment_type != patient_type_filter:
                        continue

                    patient = patients.get(apt.patient_id)

                    appointments_data.append([
                        current_date.strftime("%Y-%m-%d"),
                        apt.appointment_time.strftime("%H:%M"),
                        f"Dr. {doctor.first_name} {doctor.last_name}",
                        doctor.specialty,
                        doctor.location,
                        apt.appointment_type.value,
                        apt.duration_minutes,
                        apt.status.value,
                        f"{patient.first_name} {patient.last_name}" if patient else "Unknown",
                        patient.primary_insurance_company if patient else "Unknown",
                        apt.created_at.strftime("%Y-%m-%d %H:%M") if hasattr(apt, 'created_at') else "N/A"
                    ])

            current_date += timedelta(days=1)

        # Write appointment data
        for row, appointment in enumerate(appointments_data, start=2):
            for col, value in enumerate(appointment, start=1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = self.border

        # Format columns
        column_widths = [12, 8, 20, 15, 15, 15, 12, 12, 20, 20, 16]
        for col, width in enumerate(column_widths, start=1):
            ws.column_dimensions[chr(64 + col)].width = width

        # Add filters
        ws.auto_filter.ref = f"A1:{chr(64 + len(headers))}{len(appointments_data) + 1}"

    def _create_doctor_schedule_sheet(self, wb: Workbook, start_date: date, end_date: date):
        """Create doctor schedule overview sheet"""

        ws = wb.create_sheet(title="Doctor Schedules")

        # Headers
        headers = ["Doctor", "Specialty", "Location", "Total Hours", "Booked Hours",
                  "Available Hours", "Utilization %", "Appointments Count"]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border

        # Calculate doctor schedule data
        doctors = db_service.get_all_doctors()
        schedule_data = []

        for doctor in doctors:
            total_hours = 0
            booked_hours = 0
            appointments_count = 0

            current_date = start_date
            while current_date <= end_date:
                # Get doctor's schedule for this day
                schedules = db_service.get_doctor_schedule(doctor.id)
                day_name = current_date.strftime("%A")
                day_schedules = [s for s in schedules if s.day_of_week == day_name]

                if day_schedules:
                    schedule = day_schedules[0]
                    # Calculate daily hours (8 hours - 1 hour lunch)
                    daily_hours = 7
                    total_hours += daily_hours

                    # Get appointments for this day
                    appointments = db_service.get_appointments_for_date(doctor.id, current_date)
                    daily_booked = sum(apt.duration_minutes for apt in appointments) / 60
                    booked_hours += daily_booked
                    appointments_count += len(appointments)

                current_date += timedelta(days=1)

            available_hours = max(0, total_hours - booked_hours)
            utilization = (booked_hours / total_hours * 100) if total_hours > 0 else 0

            schedule_data.append([
                f"Dr. {doctor.first_name} {doctor.last_name}",
                doctor.specialty,
                doctor.location,
                f"{total_hours:.1f}",
                f"{booked_hours:.1f}",
                f"{available_hours:.1f}",
                f"{utilization:.1f}%",
                appointments_count
            ])

        # Write schedule data
        for row, schedule in enumerate(schedule_data, start=2):
            for col, value in enumerate(schedule, start=1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = self.border

        # Format columns
        column_widths = [20, 15, 15, 12, 12, 12, 12, 15]
        for col, width in enumerate(column_widths, start=1):
            ws.column_dimensions[chr(64 + col)].width = width

    def _create_patient_demographics_sheet(self, wb: Workbook):
        """Create patient demographics analysis sheet"""

        ws = wb.create_sheet(title="Patient Demographics")

        # Patient summary data
        patients = db_service.get_all_patients()

        # Headers
        headers = ["Patient Name", "DOB", "Age", "Primary Insurance", "Allergies",
                  "Current Medications", "Patient Type", "Emergency Contact"]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border

        # Patient data
        for row, patient in enumerate(patients, start=2):
            # Calculate age
            age = (date.today() - patient.date_of_birth).days // 365

            patient_data = [
                f"{patient.first_name} {patient.last_name}",
                patient.date_of_birth.strftime("%Y-%m-%d"),
                age,
                patient.primary_insurance_company,
                patient.allergies or "None reported",
                patient.current_medications or "None reported",
                patient.patient_type.value,
                patient.emergency_contact_name or "Not provided"
            ]

            for col, value in enumerate(patient_data, start=1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = self.border

        # Format columns
        column_widths = [20, 12, 8, 20, 25, 25, 15, 20]
        for col, width in enumerate(column_widths, start=1):
            ws.column_dimensions[chr(64 + col)].width = width

    def _create_revenue_analysis_sheet(self, wb: Workbook, start_date: date, end_date: date):
        """Create revenue analysis sheet with charts"""

        ws = wb.create_sheet(title="Revenue Analysis")

        # Title
        ws['A1'] = "Revenue Analysis"
        ws['A1'].font = Font(size=14, bold=True)
        ws.merge_cells('A1:D1')

        # Mock revenue data (in real implementation, this would come from billing system)
        doctors = db_service.get_all_doctors()
        revenue_data = []

        headers = ["Doctor", "Appointments", "Total Revenue", "Avg Revenue/Appt"]
        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=3, column=col, value=header)
            cell.font = self.header_font
            cell.fill = self.header_fill
            cell.border = self.border

        total_revenue = 0
        for doctor in doctors:
            appointments_count = 0
            current_date = start_date
            while current_date <= end_date:
                appointments = db_service.get_appointments_for_date(doctor.id, current_date)
                appointments_count += len(appointments)
                current_date += timedelta(days=1)

            # Mock revenue calculation (in real system, integrate with billing)
            estimated_revenue = appointments_count * 200  # $200 per appointment average
            avg_revenue = estimated_revenue / appointments_count if appointments_count > 0 else 0
            total_revenue += estimated_revenue

            revenue_data.append([
                f"Dr. {doctor.first_name} {doctor.last_name}",
                appointments_count,
                f"${estimated_revenue:,.2f}",
                f"${avg_revenue:,.2f}"
            ])

        # Write revenue data
        for row, data in enumerate(revenue_data, start=4):
            for col, value in enumerate(data, start=1):
                cell = ws.cell(row=row, column=col, value=value)
                cell.border = self.border

        # Total row
        total_row = len(revenue_data) + 4
        ws[f'A{total_row}'] = "TOTAL"
        ws[f'A{total_row}'].font = Font(bold=True)
        ws[f'C{total_row}'] = f"${total_revenue:,.2f}"
        ws[f'C{total_row}'].font = Font(bold=True)

        # Format columns
        column_widths = [20, 15, 15, 15]
        for col, width in enumerate(column_widths, start=1):
            ws.column_dimensions[chr(64 + col)].width = width

    def export_patient_forms(self, patient_ids: List[int], include_medical_history: bool = True) -> str:
        """
        Export patient intake forms to Excel format

        Args:
            patient_ids: List of patient IDs to export
            include_medical_history: Whether to include medical history

        Returns:
            Path to the generated Excel file
        """

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"patient_forms_{timestamp}.xlsx"
            filepath = self.output_dir / filename

            print(f"Exporting patient forms: {filename}")

            wb = Workbook()
            ws = wb.active
            ws.title = "Patient Forms"

            # Headers
            headers = [
                "Patient ID", "Full Name", "DOB", "Phone", "Email", "Address",
                "Emergency Contact", "Emergency Phone", "Primary Insurance",
                "Member ID", "Group Number", "Allergies", "Current Medications",
                "Chief Complaint", "Medical History", "Form Status"
            ]

            for col, header in enumerate(headers, start=1):
                cell = ws.cell(row=1, column=col, value=header)
                cell.font = self.header_font
                cell.fill = self.header_fill
                cell.border = self.border

            # Get patient data
            patients = db_service.get_all_patients()
            filtered_patients = [p for p in patients if p.id in patient_ids]

            for row, patient in enumerate(filtered_patients, start=2):
                patient_data = [
                    patient.id,
                    f"{patient.first_name} {patient.last_name}",
                    patient.date_of_birth.strftime("%Y-%m-%d"),
                    patient.phone_number or "",
                    patient.email or "",
                    f"{patient.address}, {patient.city}, {patient.state} {patient.zip_code}",
                    patient.emergency_contact_name or "",
                    patient.emergency_contact_phone or "",
                    patient.primary_insurance_company or "",
                    patient.primary_member_id or "",
                    patient.primary_group_number or "",
                    patient.allergies or "None reported",
                    patient.current_medications or "None reported",
                    patient.chief_complaint or "",
                    patient.medical_history or "" if include_medical_history else "N/A",
                    "Complete"
                ]

                for col, value in enumerate(patient_data, start=1):
                    cell = ws.cell(row=row, column=col, value=value)
                    cell.border = self.border

            # Format columns
            column_widths = [10, 20, 12, 15, 25, 30, 20, 15, 20, 15, 15, 25, 25, 25, 25, 12]
            for col, width in enumerate(column_widths, start=1):
                ws.column_dimensions[chr(64 + col)].width = width

            # Save workbook
            wb.save(filepath)
            print(f"Patient forms exported: {filepath}")

            return str(filepath)

        except Exception as e:
            print(f"Error exporting patient forms: {e}")
            return ""

    def export_calendar_integration(self, start_date: date, end_date: date) -> str:
        """
        Export calendar integration file (.ics format)

        Args:
            start_date: Start date for calendar export
            end_date: End date for calendar export

        Returns:
            Path to the generated .ics file
        """

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"medical_calendar_{timestamp}.ics"
            filepath = self.output_dir / filename

            print(f"Exporting calendar integration: {filename}")

            ics_content = []
            ics_content.append("BEGIN:VCALENDAR")
            ics_content.append("VERSION:2.0")
            ics_content.append("PRODID:-//Medical AI Scheduler//EN")
            ics_content.append("CALSCALE:GREGORIAN")
            ics_content.append("METHOD:PUBLISH")
            ics_content.append("X-WR-CALNAME:Medical Appointments")
            ics_content.append("X-WR-TIMEZONE:America/New_York")

            # Get appointments data
            doctors = db_service.get_all_doctors()
            patients = {p.id: p for p in db_service.get_all_patients()}

            current_date = start_date
            while current_date <= end_date:
                for doctor in doctors:
                    appointments = db_service.get_appointments_for_date(doctor.id, current_date)

                    for apt in appointments:
                        patient = patients.get(apt.patient_id)

                        start_datetime = datetime.combine(current_date, apt.appointment_time)
                        end_datetime = start_datetime + timedelta(minutes=apt.duration_minutes)

                        ics_content.extend([
                            "BEGIN:VEVENT",
                            f"DTSTART:{start_datetime.strftime('%Y%m%dT%H%M%S')}",
                            f"DTEND:{end_datetime.strftime('%Y%m%dT%H%M%S')}",
                            f"SUMMARY:Appointment - {patient.first_name} {patient.last_name}" if patient else "Appointment",
                            f"DESCRIPTION:Doctor: Dr. {doctor.first_name} {doctor.last_name}\\nSpecialty: {doctor.specialty}\\nDuration: {apt.duration_minutes} minutes\\nType: {apt.appointment_type.value}",
                            f"LOCATION:{doctor.location}",
                            f"UID:{apt.id}-{current_date.strftime('%Y%m%d')}-medical-scheduler",
                            f"DTSTAMP:{datetime.now().strftime('%Y%m%dT%H%M%SZ')}",
                            "STATUS:CONFIRMED",
                            "END:VEVENT"
                        ])

                current_date += timedelta(days=1)

            ics_content.append("END:VCALENDAR")

            # Write to file
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write('\n'.join(ics_content))

            print(f"Calendar file exported: {filepath}")
            return str(filepath)

        except Exception as e:
            print(f"Error exporting calendar: {e}")
            return ""

    def get_export_history(self) -> List[Dict]:
        """Get history of exported files"""

        exports = []
        if self.output_dir.exists():
            for file in self.output_dir.iterdir():
                if file.is_file() and file.suffix in ['.xlsx', '.ics']:
                    stat = file.stat()
                    exports.append({
                        "filename": file.name,
                        "size": f"{stat.st_size / 1024:.1f} KB",
                        "created": datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
                        "type": "Excel" if file.suffix == '.xlsx' else "Calendar"
                    })

        return sorted(exports, key=lambda x: x['created'], reverse=True)

# Global service instance
excel_service = ExcelExportService()