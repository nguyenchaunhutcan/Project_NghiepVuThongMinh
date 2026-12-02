import ai.onnxruntime.*;
import java.nio.file.*;
import java.util.*;

/** Offline parity check using the exact ONNX Runtime JAR shipped by the backend. */
public final class EquityOnnxParity {
    public static void main(String[] args) throws Exception {
        Path directory = Path.of(args[0]);
        try (OrtEnvironment env = OrtEnvironment.getEnvironment();
             OrtSession.SessionOptions options = new OrtSession.SessionOptions()) {
            options.setIntraOpNumThreads(2);
            options.setInterOpNumThreads(1);
            for (Path model : Files.list(directory).filter(p -> p.toString().endsWith(".onnx")).sorted().toList()) {
                String name = model.getFileName().toString().replace(".onnx", "");
                List<String> lines = Files.readAllLines(directory.resolve(name + "_parity.csv"));
                List<String> header = Arrays.asList(lines.get(0).split(","));
                int expectedColumn = header.indexOf("expected_python");
                if (expectedColumn < 3) throw new IllegalArgumentException("Invalid fixture schema");
                double maxError = 0;
                try (OrtSession session = env.createSession(model.toString(), options)) {
                    String input = session.getInputNames().iterator().next();
                    for (String row : lines.subList(1, lines.size())) {
                        String[] fields = row.split(",");
                        float[][] features = new float[1][expectedColumn - 2];
                        for (int c = 2; c < expectedColumn; c++) features[0][c - 2] = Float.parseFloat(fields[c]);
                        double expected = Double.parseDouble(fields[expectedColumn]);
                        try (OnnxTensor tensor = OnnxTensor.createTensor(env, features);
                             OrtSession.Result result = session.run(Map.of(input, tensor))) {
                            Object value = result.get(0).getValue();
                            double actual;
                            if (value instanceof float[][] v) actual = v[0][0];
                            else if (value instanceof float[] v) actual = v[0];
                            else if (value instanceof double[][] v) actual = v[0][0];
                            else if (value instanceof double[] v) actual = v[0];
                            else throw new IllegalStateException("Unexpected model output: " + value.getClass());
                            double error = Math.abs(actual - expected);
                            maxError = Math.max(maxError, error);
                            if (!Double.isFinite(actual) || error > 1e-5 + Math.abs(expected) * 1e-4)
                                throw new IllegalStateException("Parity failed " + name + ": " + actual + " versus " + expected);
                        }
                    }
                }
                System.out.println(name + " rows=" + (lines.size() - 1) + " max_absolute_error=" + maxError);
            }
        }
    }
}
