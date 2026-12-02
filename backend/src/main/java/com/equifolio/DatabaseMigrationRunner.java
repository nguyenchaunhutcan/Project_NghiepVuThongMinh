package com.equifolio;

import java.sql.*;
import org.flywaydb.core.Flyway;

/** One-shot privileged deployment job, never started by the web application. */
public final class DatabaseMigrationRunner {
    private DatabaseMigrationRunner() {}
    private static String env(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) throw new IllegalStateException(key + " must be configured");
        return value;
    }
    public static void main(String[] args) throws Exception {
        String url = "jdbc:postgresql://" + env("DB_HOST") + ":" + env("DB_PORT") + "/" + env("DB_NAME");
        String user = env("DB_USER"), password = env("DB_PASSWORD"), appPassword = env("DB_APP_PASSWORD");
        if (appPassword.length() < 32 || appPassword.equals(password))
            throw new IllegalStateException("DB_APP_PASSWORD must be separate and at least 32 characters");
        Flyway.configure().dataSource(url, user, password).baselineOnMigrate(true).load().migrate();
        try (Connection db = DriverManager.getConnection(url, user, password); Statement sql = db.createStatement()) {
            db.setAutoCommit(false);
            sql.execute("DO $$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='equifolio_app') THEN CREATE ROLE equifolio_app LOGIN; END IF; END $$");
            try (PreparedStatement p = db.prepareStatement("SELECT format('ALTER ROLE equifolio_app WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD %L', ?::text)")) {
                p.setString(1, appPassword);
                try (ResultSet result = p.executeQuery()) { result.next(); sql.execute(result.getString(1)); }
            }
            sql.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC");
            sql.execute("GRANT USAGE ON SCHEMA public TO equifolio_app");
            sql.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO equifolio_app");
            sql.execute("REVOKE ALL ON TABLE public.flyway_schema_history FROM equifolio_app");
            sql.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO equifolio_app");
            sql.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO equifolio_app");
            sql.execute("ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO equifolio_app");
            db.commit();
        }
        System.out.println("Database migrations and application grants completed.");
    }
}
