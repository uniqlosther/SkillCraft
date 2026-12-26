package dev.example.missingdbclose;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class DatabaseLoader {
    public void load() throws SQLException {
        Connection connection = DriverManager.getConnection("jdbc:sqlite:fixture.db");
        Statement statement = connection.createStatement();
        ResultSet result = statement.executeQuery("SELECT 1");
        result.next();
    }
}
