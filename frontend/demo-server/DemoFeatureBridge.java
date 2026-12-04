package com.equifolio.optimizer;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** Run the application's existing feature implementations for the local demo. */
public class DemoFeatureBridge {
    private static List<ShockFeatures.Bar> bars(String filename) throws Exception {
        var result = new ArrayList<ShockFeatures.Bar>();
        for (String line : Files.readAllLines(Path.of(filename))) {
            String[] row = line.split(",");
            result.add(new ShockFeatures.Bar(LocalDate.parse(row[0]),
                Double.parseDouble(row[1]), Double.parseDouble(row[2]),
                Double.parseDouble(row[3]), Double.parseDouble(row[4]), Double.parseDouble(row[5])));
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        var input = ShockFeatures.calculate(bars(args[0]), bars(args[1]), List.of(args[2].split(",")));
        System.out.println("{\"features\":" + Arrays.toString(input.features())
            + ",\"sigma\":" + input.sigma() + ",\"session\":\"" + input.session()
            + "\",\"previousSession\":\"" + input.previousSession() + "\"}");
    }
}
