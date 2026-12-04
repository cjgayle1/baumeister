import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.EmptyBlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.FenceGateBlock;
import net.minecraft.world.level.block.IronBarsBlock;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.StairBlock;
import net.minecraft.world.level.block.WallBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import net.minecraft.world.phys.shapes.BooleanOp;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * The shape facts probe (ADR-023): per block state, what vanilla's connection rules ask of a
 * neighbour, computed by the pinned server jar itself. `scripts/gen_registry.py` runs it in a
 * throwaway container and turns its output into the committed facts table.
 *
 * One JSON object per line: {"block", "classes"} per block, then {"block", "properties",
 * "facts"} per state. Bit order of facts: sturdy north, east, south, west, full block, covers
 * post, covers north, east, south, west.
 */
public class ShapeFacts {
    private static final Direction[] SIDES = {
        Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST
    };

    public static void main(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        VoxelShape post = (VoxelShape) wallField("TEST_SHAPE_POST");
        @SuppressWarnings("unchecked")
        Map<Direction, VoxelShape> wall = (Map<Direction, VoxelShape>) wallField("TEST_SHAPES_WALL");
        List<String> lines = new ArrayList<>();
        for (Block block : BuiltInRegistries.BLOCK) {
            String name = BuiltInRegistries.BLOCK.getKey(block).toString();
            lines.add("{\"block\": \"" + name + "\", \"classes\": [" + classes(block) + "]}");
            for (BlockState state : block.getStateDefinition().getPossibleStates()) {
                lines.add(
                    "{\"block\": \"" + name + "\", \"properties\": {" + properties(state)
                        + "}, \"facts\": " + facts(state, post, wall) + "}"
                );
            }
        }
        Path out = Path.of(args.length > 0 ? args[0] : "shape-facts.jsonl");
        try (PrintWriter writer = new PrintWriter(Files.newBufferedWriter(out, StandardCharsets.UTF_8))) {
            for (String line : lines) {
                writer.print(line);
                writer.print('\n');
            }
        }
        System.out.println("wrote " + lines.size() + " lines to " + out);
    }

    private static Object wallField(String name) throws Exception {
        Field field = WallBlock.class.getDeclaredField(name);
        field.setAccessible(true);
        return field.get(null);
    }

    private static String classes(Block block) {
        List<String> found = new ArrayList<>();
        if (block instanceof LeavesBlock) found.add("\"leaves\"");
        if (block instanceof FenceGateBlock) found.add("\"fence_gate\"");
        if (block instanceof IronBarsBlock) found.add("\"bars\"");
        if (block instanceof StairBlock) found.add("\"stairs\"");
        if (block instanceof DoorBlock) found.add("\"door\"");
        if (block instanceof WallBlock) found.add("\"wall_block\"");
        return String.join(", ", found);
    }

    private static String properties(BlockState state) {
        return state.getValues()
            .map(value -> "\"" + value.property().getName() + "\": \"" + value.valueName() + "\"")
            .sorted()
            .collect(Collectors.joining(", "));
    }

    private static int facts(BlockState state, VoxelShape post, Map<Direction, VoxelShape> wall) {
        EmptyBlockGetter level = EmptyBlockGetter.INSTANCE;
        BlockPos pos = BlockPos.ZERO;
        int bits = 0;
        for (int i = 0; i < SIDES.length; i++) {
            if (state.isFaceSturdy(level, pos, SIDES[i])) bits |= 1 << i;
        }
        if (state.isCollisionShapeFullBlock(level, pos)) bits |= 1 << 4;
        VoxelShape below = state.getCollisionShape(level, pos).getFaceShape(Direction.DOWN);
        if (covers(below, post)) bits |= 1 << 5;
        for (int i = 0; i < SIDES.length; i++) {
            if (covers(below, wall.get(SIDES[i]))) bits |= 1 << (6 + i);
        }
        return bits;
    }

    private static boolean covers(VoxelShape above, VoxelShape test) {
        return !Shapes.joinIsNotEmpty(test, above, BooleanOp.ONLY_FIRST);
    }
}
