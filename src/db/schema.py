"""Database schema creation."""


def create_tables(conn) -> None:
    """Create all database tables."""
    with conn.cursor() as cur:
        # Brokers table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS brokers (
                id VARCHAR(50) PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                phone VARCHAR(20) NOT NULL,
                email VARCHAR(255) NOT NULL,
                calendar_id VARCHAR(100),
                agency_name VARCHAR(255),
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Clients table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                id VARCHAR(50) PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                phone VARCHAR(20) NOT NULL,
                email VARCHAR(255),
                date_of_birth DATE,
                zip_code VARCHAR(10),
                current_plan_carrier VARCHAR(100),
                current_plan_name VARCHAR(100),
                current_plan_type VARCHAR(50),
                monthly_premium DECIMAL(10, 2),
                has_dental BOOLEAN DEFAULT FALSE,
                has_vision BOOLEAN DEFAULT FALSE,
                household_size INTEGER DEFAULT 1,
                assigned_broker_id VARCHAR(50) REFERENCES brokers(id),
                preferred_contact_time VARCHAR(20),
                consent_status VARCHAR(20) DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Products table (dental/vision plans)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id VARCHAR(50) PRIMARY KEY,
                product_type VARCHAR(20) NOT NULL CHECK (product_type IN ('dental', 'vision')),
                name VARCHAR(100) NOT NULL,
                carrier VARCHAR(100) NOT NULL,
                monthly_premium_min DECIMAL(10, 2) NOT NULL,
                monthly_premium_max DECIMAL(10, 2) NOT NULL,
                annual_maximum DECIMAL(10, 2),
                deductible DECIMAL(10, 2),
                coverage_details JSONB,
                highlights JSONB,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Appointments table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id SERIAL PRIMARY KEY,
                confirmation_number VARCHAR(50) UNIQUE NOT NULL,
                client_id VARCHAR(50) REFERENCES clients(id),
                broker_id VARCHAR(50) REFERENCES brokers(id),
                appointment_date DATE NOT NULL,
                appointment_time VARCHAR(20) NOT NULL,
                appointment_type VARCHAR(50) NOT NULL,
                status VARCHAR(20) DEFAULT 'scheduled'
                    CHECK (status IN ('scheduled', 'completed', 'cancelled', 'no_show')),
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Opt-outs table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS opt_outs (
                id SERIAL PRIMARY KEY,
                client_id VARCHAR(50) REFERENCES clients(id),
                phone VARCHAR(20),
                reason TEXT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Call outcomes table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS call_outcomes (
                id SERIAL PRIMARY KEY,
                client_id VARCHAR(50) REFERENCES clients(id),
                disposition VARCHAR(50) NOT NULL,
                duration_seconds INTEGER,
                notes TEXT,
                appointment_id INTEGER REFERENCES appointments(id),
                transcript_url TEXT,
                recording_url TEXT,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Broker availability slots table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS broker_availability (
                id SERIAL PRIMARY KEY,
                broker_id VARCHAR(50) REFERENCES brokers(id),
                slot_date DATE NOT NULL,
                slot_time VARCHAR(20) NOT NULL,
                is_available BOOLEAN DEFAULT TRUE,
                UNIQUE(broker_id, slot_date, slot_time)
            )
        """)

        # Create indexes
        cur.execute("CREATE INDEX IF NOT EXISTS idx_clients_phone ON clients(phone)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_clients_broker ON clients(assigned_broker_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_appointments_client ON appointments(client_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_appointments_date ON appointments(appointment_date)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_opt_outs_client ON opt_outs(client_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_call_outcomes_client ON call_outcomes(client_id)")
