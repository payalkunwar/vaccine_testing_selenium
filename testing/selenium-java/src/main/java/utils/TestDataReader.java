package utils;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Loads centralized structured test data from testdata.json.
 */
public final class TestDataReader {

    private static final ObjectMapper MAPPER = new ObjectMapper();
    private static JsonNode root;

    private TestDataReader() {
    }

    private static synchronized JsonNode getRoot() {
        if (root == null) {
            File file = new File(ConfigReader.getTestDataPath());
            try {
                root = MAPPER.readTree(file);
            } catch (IOException e) {
                throw new RuntimeException("Failed to load test data file: " + file.getAbsolutePath(), e);
            }
        }
        return root;
    }

    public static String getPatientField(String field) {
        return getRoot().path("patientProfile").path(field).asText();
    }

    public static List<String> getPriorityCategories() {
        List<String> list = new ArrayList<>();
        for (JsonNode node : getRoot().path("priorityCategories")) {
            list.add(node.asText());
        }
        return list;
    }

    public static Map<String, List<String>> getVaccinesByCategory() {
        Map<String, List<String>> map = new LinkedHashMap<>();
        JsonNode vaccinesNode = getRoot().path("vaccinesByCategory");
        vaccinesNode.fields().forEachRemaining(entry -> {
            List<String> vaccines = new ArrayList<>();
            for (JsonNode v : entry.getValue()) {
                vaccines.add(v.asText());
            }
            map.put(entry.getKey(), vaccines);
        });
        return map;
    }

    public static int getHospitalLimit(String category) {
        return getRoot().path("hospitalLimits").path(category).asInt();
    }

    public static List<Map<String, String>> getPriorityBatchUsers() {
        List<Map<String, String>> users = new ArrayList<>();
        for (JsonNode node : getRoot().path("priorityBatchUsers")) {
            Map<String, String> row = new LinkedHashMap<>();
            node.fields().forEachRemaining(f -> row.put(f.getKey(), f.getValue().asText()));
            users.add(row);
        }
        return users;
    }
}
