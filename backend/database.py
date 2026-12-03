
import os
import psycopg


def get_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is not set")

    return psycopg.connect(database_url)


def initialize_database():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bridge_status (
                    bridge_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    status_text TEXT NOT NULL,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bridge_status_history (
                    id BIGSERIAL PRIMARY KEY,
                    bridge_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    status_text TEXT NOT NULL,
                    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS push_devices (
                    id BIGSERIAL PRIMARY KEY,
                    expo_push_token TEXT NOT NULL UNIQUE,
                    platform TEXT NOT NULL DEFAULT 'android',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notification_schedules (
                    id BIGSERIAL PRIMARY KEY,
                    device_id BIGINT NOT NULL
                        REFERENCES push_devices(id) ON DELETE CASCADE,
                    notification_time TIME NOT NULL,
                    timezone TEXT NOT NULL DEFAULT 'America/Toronto',
                    enabled BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notification_schedule_bridges (
                    schedule_id BIGINT NOT NULL
                        REFERENCES notification_schedules(id) ON DELETE CASCADE,
                    bridge_id TEXT NOT NULL CHECK (
                        bridge_id IN (
                            'lakeshore',
                            'carlton',
                            'queenston',
                            'glendale',
                            'highway-20'
                        )
                    ),
                    PRIMARY KEY (schedule_id, bridge_id)
                )
            """)

def save_bridge_statuses(bridges):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            for bridge in bridges:
                bridge_id = bridge["id"]
                status = bridge["status"]

                cursor.execute(
                    """
                    SELECT status
                    FROM bridge_status
                    WHERE bridge_id = %s
                    FOR UPDATE
                    """,
                    (bridge_id,),
                )

                previous = cursor.fetchone()

                cursor.execute(
                    """
                    INSERT INTO bridge_status (
                        bridge_id, name, status, status_text, updated_at
                    )
                    VALUES (%s, %s, %s, %s, NOW())
                    ON CONFLICT (bridge_id)
                    DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        status_text = EXCLUDED.status_text,
                        updated_at = NOW()
                    """,
                    (
                        bridge_id,
                        bridge["name"],
                        status,
                        bridge["status_text"],
                    ),
                )

                # Record the first status or an actual status change.
                if previous is None or previous[0] != status:
                    cursor.execute(
                        """
                        INSERT INTO bridge_status_history (
                            bridge_id, name, status, status_text
                        )
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            bridge_id,
                            bridge["name"],
                            status,
                            bridge["status_text"],
                        ),
                    )

def get_bridge_statuses():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT bridge_id, name, status, status_text
                FROM bridge_status
                ORDER BY
                    CASE bridge_id
                        WHEN 'lakeshore' THEN 1
                        WHEN 'carlton' THEN 2
                        WHEN 'queenston' THEN 3
                        WHEN 'glendale' THEN 4
                        WHEN 'highway-20' THEN 5
                        ELSE 6
                    END
            """)

            rows = cursor.fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "status": row[2],
            "status_text": row[3],
        }
        for row in rows
    ]


def get_bridge_history(bridge_id=None, limit=100):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            if bridge_id:
                cursor.execute(
                    """
                    SELECT id, bridge_id, name, status, status_text, recorded_at
                    FROM bridge_status_history
                    WHERE bridge_id = %s
                    ORDER BY recorded_at DESC
                    LIMIT %s
                    """,
                    (bridge_id, limit),
                )
            else:
                cursor.execute(
                    """
                    SELECT id, bridge_id, name, status, status_text, recorded_at
                    FROM bridge_status_history
                    ORDER BY recorded_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )

            rows = cursor.fetchall()

    return [
        {
            "id": row[0],
            "bridge_id": row[1],
            "name": row[2],
            "status": row[3],
            "status_text": row[4],
            "recorded_at": row[5].isoformat(),
        }
        for row in rows
    ]
def register_push_device(expo_push_token, platform="android"):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO push_devices (
                    expo_push_token,
                    platform,
                    updated_at
                )
                VALUES (%s, %s, NOW())
                ON CONFLICT (expo_push_token)
                DO UPDATE SET
                    updated_at = NOW(),
                    platform = EXCLUDED.platform
                RETURNING id
                """,
                (expo_push_token, platform),
            )

            row = cursor.fetchone()

    return row[0]