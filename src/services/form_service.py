#!/usr/bin/env python3
"""
Form Processing Service
Handles PDF form integration and processing
"""

import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional

class FormService:
    """Service for handling patient intake forms"""

    def __init__(self):
        self.forms_dir = Path(__file__).parent.parent.parent / "forms"
        self.forms_dir.mkdir(exist_ok=True)

        # Path to the provided intake form
        self.intake_form_pdf = Path(__file__).parent.parent.parent / "New Patient Intake Form.pdf"

    def prepare_intake_form(self, patient_data: Dict) -> Optional[str]:
        """
        Prepare patient intake form using the provided PDF
        For now, we'll copy the original form and note patient details
        In a full implementation, you'd fill the PDF with patient data
        """

        if not self.intake_form_pdf.exists():
            print(f"Intake form PDF not found at {self.intake_form_pdf}")
            return None

        try:
            patient_name = f"{patient_data.get('first_name', 'Patient')}_{patient_data.get('last_name', 'Unknown')}"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_filename = f"intake_form_{patient_name}_{timestamp}.pdf"
            output_path = self.forms_dir / output_filename

            # Copy the form (in a real implementation, you'd populate it with patient data)
            shutil.copy2(self.intake_form_pdf, output_path)

            print(f"Intake form prepared: {output_path}")
            return str(output_path)

        except Exception as e:
            print(f"Error preparing intake form: {e}")
            return None

    def create_appointment_confirmation_html(self, patient_data: Dict, appointment_data: Dict) -> str:
        """Create EXACT replica of intake_form_new.html with patient data filled in"""

        first_name = patient_data.get('first_name', '')
        last_name = patient_data.get('last_name', '')
        patient_email = patient_data.get('email', '')
        phone = patient_data.get('phone', '')
        date_of_birth = patient_data.get('date_of_birth', patient_data.get('dob', ''))
        # Convert date format if needed (YYYY-MM-DD for HTML date input)
        if date_of_birth and '/' in date_of_birth:
            try:
                # Convert MM/DD/YYYY to YYYY-MM-DD
                from datetime import datetime
                parsed_date = datetime.strptime(date_of_birth, '%m/%d/%Y')
                date_of_birth = parsed_date.strftime('%Y-%m-%d')
            except ValueError:
                pass
        chief_complaint = patient_data.get('chief_complaint', 'Allergy consultation')

        # Extract insurance information if available
        insurance_company = patient_data.get('insurance_company', patient_data.get('primary_insurance', ''))
        member_id = patient_data.get('member_id', patient_data.get('insurance_member_id', ''))
        group_number = patient_data.get('group_number', patient_data.get('insurance_group', ''))

        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Patient Intake Form - Northgate Allergy & Wellness</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .form-group {{ margin-bottom: 15px; }}
        .form-row {{ display: flex; gap: 20px; }}
        .form-row > div {{ flex: 1; }}
        label {{ font-weight: bold; }}
        input, textarea, select {{ width: 100%; padding: 5px; margin-top: 5px; }}
        .header {{ text-align: center; margin-bottom: 30px; }}
        .section {{ border: 1px solid #ccc; padding: 15px; margin-bottom: 20px; }}
        .section h3 {{ margin-top: 0; color: #2E86AB; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Northgate Allergy & Wellness</h1>
        <p>456 Healthcare Boulevard, Suite 300 | Phone: (555) 123-4567</p>
        <h2>New Patient Intake Form</h2>
        <p><em>Please complete this form and bring it to your appointment or submit online 24 hours before your visit.</em></p>
    </div>

    <div class="section">
        <h3>PATIENT INFORMATION</h3>
        <div class="form-row">
            <div>
                <label>Last Name *</label>
                <input type="text" value="{last_name}" />
            </div>
            <div>
                <label>First Name *</label>
                <input type="text" value="{first_name}" />
            </div>
            <div>
                <label>Middle Initial</label>
                <input type="text" value="" />
            </div>
        </div>

        <div class="form-row">
            <div>
                <label>Date of Birth *</label>
                <input type="date" value="{date_of_birth}" />
            </div>
            <div>
                <label>Gender *</label>
                <select>
                    <option>Male</option>
                    <option>Female</option>
                    <option>Other</option>
                </select>
            </div>
        </div>

        <div class="form-row">
            <div>
                <label>Home Phone</label>
                <input type="tel" />
            </div>
            <div>
                <label>Cell Phone *</label>
                <input type="tel" value="{phone}" />
            </div>
            <div>
                <label>Email Address *</label>
                <input type="email" value="{patient_email}" />
            </div>
        </div>

        <div class="form-group">
            <label>Street Address *</label>
            <input type="text" />
        </div>

        <div class="form-row">
            <div>
                <label>City *</label>
                <input type="text" />
            </div>
            <div>
                <label>State *</label>
                <input type="text" />
            </div>
            <div>
                <label>ZIP Code *</label>
                <input type="text" />
            </div>
        </div>
    </div>

    <div class="section">
        <h3>EMERGENCY CONTACT</h3>
        <div class="form-row">
            <div>
                <label>Emergency Contact Name *</label>
                <input type="text" />
            </div>
            <div>
                <label>Relationship *</label>
                <input type="text" />
            </div>
            <div>
                <label>Phone Number *</label>
                <input type="tel" />
            </div>
        </div>
    </div>

    <div class="section">
        <h3>INSURANCE INFORMATION</h3>
        <div class="form-row">
            <div>
                <h4>Primary Insurance</h4>
                <label>Insurance Company:</label>
                <input type="text" value="{insurance_company}" />
                <label>Member ID:</label>
                <input type="text" value="{member_id}" />
                <label>Group Number:</label>
                <input type="text" value="{group_number}" />
            </div>
            <div>
                <h4>Secondary Insurance (if applicable)</h4>
                <label>Insurance Company:</label>
                <input type="text" />
                <label>Member ID:</label>
                <input type="text" />
                <label>Group Number:</label>
                <input type="text" />
            </div>
        </div>
        <p><strong>Note:</strong> Please bring insurance cards and photo ID to your appointment.</p>
    </div>

    <div class="section">
        <h3>CHIEF COMPLAINT & SYMPTOMS</h3>
        <div class="form-group">
            <label>What is the primary reason for your visit today? *</label>
            <textarea rows="4" placeholder="Please describe your main concern or symptoms...">{chief_complaint}</textarea>
        </div>

        <div class="form-group">
            <label>How long have you been experiencing these symptoms?</label>
            <div>
                <input type="checkbox" /> Less than 1 week
                <input type="checkbox" /> 1-4 weeks
                <input type="checkbox" /> 1-6 months
                <input type="checkbox" /> More than 6 months
            </div>
        </div>

        <div class="form-group">
            <label>Please check all symptoms you are currently experiencing:</label>
            <div class="form-row">
                <div>
                    <input type="checkbox" /> Sneezing<br>
                    <input type="checkbox" /> Runny nose<br>
                    <input type="checkbox" /> Stuffy nose<br>
                    <input type="checkbox" /> Itchy eyes<br>
                    <input type="checkbox" /> Watery eyes<br>
                    <input type="checkbox" /> Skin rash/hives
                </div>
                <div>
                    <input type="checkbox" /> Wheezing<br>
                    <input type="checkbox" /> Shortness of breath<br>
                    <input type="checkbox" /> Coughing<br>
                    <input type="checkbox" /> Chest tightness<br>
                    <input type="checkbox" /> Sinus pressure<br>
                    <input type="checkbox" /> Headaches
                </div>
            </div>
        </div>
    </div>

    <div class="section">
        <h3>ALLERGY HISTORY</h3>
        <div class="form-group">
            <label>Do you have any known allergies? *</label>
            <div>
                <input type="radio" name="allergies" /> Yes
                <input type="radio" name="allergies" /> No
                <input type="radio" name="allergies" /> Not sure
            </div>
        </div>

        <div class="form-group">
            <label>If yes, please list all known allergies and reactions:</label>
            <textarea rows="3" placeholder="Include foods, medications, environmental allergens, etc."></textarea>
        </div>

        <div class="form-group">
            <label>Have you ever had allergy testing before?</label>
            <div>
                <input type="checkbox" /> Yes - When: ____________
                <input type="checkbox" /> No
            </div>
        </div>

        <div class="form-group">
            <label>Have you ever used an EpiPen or had a severe allergic reaction?</label>
            <div>
                <input type="radio" name="epipen" /> Yes
                <input type="radio" name="epipen" /> No
            </div>
        </div>
    </div>

    <div class="section">
        <h3>CURRENT MEDICATIONS</h3>
        <div class="form-group">
            <label>Please list ALL current medications, vitamins, and supplements:</label>
            <textarea rows="4" placeholder="Include prescription medications, over-the-counter drugs, vitamins, and herbal supplements. Include dosage if known."></textarea>
        </div>

        <div class="form-group">
            <label>Are you currently taking any of these allergy medications?</label>
            <div class="form-row">
                <div>
                    <input type="checkbox" /> Claritin (loratadine)<br>
                    <input type="checkbox" /> Zyrtec (cetirizine)<br>
                    <input type="checkbox" /> Allegra (fexofenadine)
                </div>
                <div>
                    <input type="checkbox" /> Benadryl (diphenhydramine)<br>
                    <input type="checkbox" /> Flonase/Nasacort (nasal sprays)<br>
                    <input type="checkbox" /> Other: ________________
                </div>
            </div>
        </div>
    </div>

    <div class="section">
        <h3>MEDICAL HISTORY</h3>
        <div class="form-group">
            <label>Please check any conditions you have or have had:</label>
            <div class="form-row">
                <div>
                    <input type="checkbox" /> Asthma<br>
                    <input type="checkbox" /> Eczema<br>
                    <input type="checkbox" /> Sinus infections<br>
                    <input type="checkbox" /> Pneumonia<br>
                    <input type="checkbox" /> Bronchitis
                </div>
                <div>
                    <input type="checkbox" /> High blood pressure<br>
                    <input type="checkbox" /> Heart disease<br>
                    <input type="checkbox" /> Diabetes<br>
                    <input type="checkbox" /> Other: ________________
                </div>
            </div>
        </div>

        <div class="form-group">
            <label>Family history of allergies or asthma:</label>
            <textarea rows="2" placeholder="Please describe any family history of allergies, asthma, or related conditions"></textarea>
        </div>
    </div>

    <div class="section">
        <h3>IMPORTANT PRE-VISIT INSTRUCTIONS</h3>
        <div style="background-color: #fff3cd; padding: 10px; border-left: 4px solid #ffc107;">
            <h4>CRITICAL: If allergy testing is planned, you MUST stop the following medications 7 days before your appointment:</h4>
            <ul>
                <li>All antihistamines (Claritin, Zyrtec, Allegra, Benadryl)</li>
                <li>Cold medications containing antihistamines</li>
                <li>Sleep aids like Tylenol PM</li>
            </ul>
            <p><strong>You MAY continue:</strong> Nasal sprays (Flonase, Nasacort), asthma inhalers, and prescription medications</p>
        </div>

        <div class="form-group">
            <label>I understand the pre-visit medication instructions: *</label>
            <div>
                <input type="checkbox" /> Yes, I understand and will follow instructions
                <input type="checkbox" /> I have questions about these instructions
            </div>
        </div>
    </div>

    <div class="section">
        <h3>PATIENT ACKNOWLEDGMENT</h3>
        <p>I certify that the information provided is accurate and complete to the best of my knowledge. I understand that providing false information may affect my treatment and care.</p>

        <div class="form-row">
            <div>
                <label>Patient Signature:</label>
                <input type="text" style="border-top: none; border-left: none; border-right: none; border-bottom: 1px solid #000;" />
            </div>
            <div>
                <label>Date:</label>
                <input type="date" />
            </div>
        </div>

        <div style="border-top: 2px solid #ccc; margin-top: 30px; padding-top: 15px;">
            <h4>For Office Use Only</h4>
            <p>Date Received: __________ | Staff Initial: __________ | Chart #: __________</p>
            <p>Northgate Allergy & Wellness | 456 Healthcare Boulevard, Suite 300 | Phone: (555) 123-4567</p>
            <p><em>Please submit this form 24 hours before your appointment or arrive 15 minutes early if completing at the office.</em></p>
        </div>
    </div>

</body>
</html>"""
        # Use string replacement instead of format to avoid CSS brace conflicts
        html_content = html_content.replace('{first_name}', first_name)
        html_content = html_content.replace('{last_name}', last_name)
        html_content = html_content.replace('{patient_email}', patient_email)
        html_content = html_content.replace('{phone}', phone)
        html_content = html_content.replace('{date_of_birth}', date_of_birth)
        html_content = html_content.replace('{chief_complaint}', chief_complaint)
        html_content = html_content.replace('{insurance_company}', insurance_company)
        html_content = html_content.replace('{member_id}', member_id)
        html_content = html_content.replace('{group_number}', group_number)

        return html_content

# Global form service instance
form_service = FormService()