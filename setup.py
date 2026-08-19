"""
Setup script for the Medical AI Scheduler
Initializes the project with synthetic data and database setup
"""

import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.utils.data_generator import generate_all_data
from src.services.database import db_service
from config.settings import settings

def setup_project():
    """Initialize the project with all necessary data and configurations"""

    print("Setting up Medical AI Scheduler...")
    print("=" * 50)

    # 1. Create necessary directories
    print("Creating project directories...")
    settings.DATA_DIR.mkdir(exist_ok=True)
    settings.TEMPLATES_DIR.mkdir(exist_ok=True)

    # 2. Generate synthetic data
    print("\nGenerating synthetic data...")
    try:
        patients_file, doctors_file = generate_all_data()
        print(f"Patient data: {patients_file}")
        print(f"Doctor data: {doctors_file}")
    except Exception as e:
        print(f"Error generating data: {e}")
        return False

    # 3. Initialize database
    print("\n Setting up database...")
    try:
        # Load patient data
        patient_count = db_service.load_patients_from_csv(str(patients_file))
        print(f"Loaded {patient_count} patients into database")

        # Load doctor data
        doctor_count = db_service.load_doctors_from_excel(str(doctors_file))
        print(f"Loaded {doctor_count} records (doctors + schedules) into database")

    except Exception as e:
        print(f"Error setting up database: {e}")
        return False

    # 4. Create environment file reminder
    env_file = project_root / ".env"
    if not env_file.exists():
        print("\n Please create .env file with your API keys:")
        print(f"   Copy {project_root / '.env.example'} to {env_file}")
        print("   Add your GEMINI_API_KEY")

    print("\nProject setup completed successfully!")
    print("\nNext steps:")
    print("1. Add your GEMINI_API_KEY to .env file")
    print("2. Run: python -m streamlit run app.py")
    print("3. Start building your AI scheduling agent!")

    return True

if __name__ == "__main__":
    success = setup_project()
    sys.exit(0 if success else 1)