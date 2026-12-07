"""A* grid planner, built on the original app/path_planner.py.

Kept from the original: A* over an 8-connected grid, the gradient
smoothing pass, and plan_path chaining segments through goals in order.
Fixed from the original: the grid axes were swapped. The grid is now
nx cells along X (field_length) by ny cells along Y (field_width),
matching his data files. Smoothing now also keeps endpoints exact,
clamps points inside the field, and reverts any smoothed point that
lands inside an inflated obstacle.
"""
import math
import heapq


class GridNode:
    def __init__(self, x, y, cost=0, parent=None):
        self.x = x
        self.y = y
        self.cost = cost
        self.parent = parent

    def __lt__(self, other):
        return self.cost < other.cost

    def pos(self):
        return (self.x, self.y)


class PathPlanner:
    def __init__(self, game_config, robot_config, resolution=0.2):
        self.game = game_config
        self.robot = robot_config
        self.resolution = resolution
        # X is the long axis, Y is the short axis.
        self.nx = int(self.game.field_length / resolution)
        self.ny = int(self.game.field_width / resolution)

    def is_obstacle(self, gx, gy):
        rx, ry = gx * self.resolution, gy * self.resolution
        for obj in self.game.blocking_elements():
            # Robot length runs along X, robot width along Y.
            # Element width runs along X, height along Y.
            if (abs(rx - obj.x) < (obj.width + self.robot.length) / 2
                    and abs(ry - obj.y) < (obj.height + self.robot.width) / 2):
                return True
        return False

    def _point_in_obstacle(self, x, y):
        for obj in self.game.blocking_elements():
            if (abs(x - obj.x) < (obj.width + self.robot.length) / 2
                    and abs(y - obj.y) < (obj.height + self.robot.width) / 2):
                return True
        return False

    def resolve_goal(self, goal):
        """If a goal is a target structure, return its approach point
        0.8 m outside the face toward the field centre. Notes and
        plain waypoints are returned unchanged, so the robot drives
        right to a game piece it has to collect."""
        target = self.game.target_at(goal[0], goal[1])
        if target is None:
            return (goal[0], goal[1])
        return self.game.approach_point_for(target)

    def _in_bounds(self, x, y):
        return 0 <= x < self.game.field_length and 0 <= y < self.game.field_width

    def _clamp_to_field(self, x, y):
        return (min(max(x, 0.0), self.game.field_length),
                min(max(y, 0.0), self.game.field_width))

    def heuristic(self, a, b):
        return math.hypot(b[0] - a[0], b[1] - a[1])

    def a_star(self, start, goal):
        if not self._in_bounds(*start) or not self._in_bounds(*goal):
            return []
        sx, sy = int(start[0] / self.resolution), int(start[1] / self.resolution)
        gx, gy = int(goal[0] / self.resolution), int(goal[1] / self.resolution)
        sx = min(sx, self.nx - 1)
        sy = min(sy, self.ny - 1)
        gx = min(gx, self.nx - 1)
        gy = min(gy, self.ny - 1)

        open_set = []
        heapq.heappush(open_set, (0, GridNode(sx, sy)))
        cost_so_far = {(sx, sy): 0}
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1),
                      (-1, -1), (1, -1), (-1, 1), (1, 1)]
        while open_set:
            _, current = heapq.heappop(open_set)
            if (current.x, current.y) == (gx, gy):
                path = []
                while current:
                    path.append((current.x * self.resolution,
                                 current.y * self.resolution))
                    current = current.parent
                return path[::-1]
            for dx, dy in directions:
                nx, ny = current.x + dx, current.y + dy
                if 0 <= nx < self.nx and 0 <= ny < self.ny:
                    if self.is_obstacle(nx, ny):
                        continue
                    step = math.hypot(dx, dy)
                    # Diagonal steps cost more, so the planner prefers
                    # straight moves when they are just as short.
                    new_cost = cost_so_far[(current.x, current.y)] + step
                    if (nx, ny) not in cost_so_far or new_cost < cost_so_far[(nx, ny)]:
                        cost_so_far[(nx, ny)] = new_cost
                        priority = new_cost + self.heuristic((nx, ny), (gx, gy))
                        heapq.heappush(open_set, (priority, GridNode(nx, ny, new_cost, current)))
        return []

    def smooth_path(self, path, alpha=0.1, beta=0.3, tolerance=1e-5):
        if not path or len(path) < 3:
            return list(path)
        new_path = [list(p) for p in path]
        change = tolerance
        guard = 0
        while change >= tolerance and guard < 1000:
            guard += 1
            change = 0.0
            for i in range(1, len(path) - 1):
                for j in range(2):
                    aux = new_path[i][j]
                    new_path[i][j] += alpha * (path[i][j] - new_path[i][j])
                    new_path[i][j] += beta * (new_path[i - 1][j] + new_path[i + 1][j]
                                              - 2.0 * new_path[i][j])
                    change += abs(aux - new_path[i][j])
        out = []
        for i, p in enumerate(new_path):
            if i == 0 or i == len(new_path) - 1:
                out.append((path[i][0], path[i][1]))
                continue
            x, y = self._clamp_to_field(p[0], p[1])
            if self._point_in_obstacle(x, y):
                out.append((path[i][0], path[i][1]))
            else:
                out.append((x, y))
        return out

    def plan_path(self, start, goals):
        """Plan from start through each goal in order. Returns [] if any leg fails.

        A goal on a target structure is planned to its approach point
        instead, so the path never drives through the structure.
        """
        resolved = [self.resolve_goal(g) for g in goals]
        full_path = []
        current = start
        for goal in resolved:
            segment = self.a_star(current, goal)
            if not segment:
                return []
            full_path.extend(segment if not full_path else segment[1:])
            current = goal
        smoothed = self.smooth_path(full_path)
        if smoothed:
            # Grid cells snap points to 0.2 m. Restore the exact start
            # and final goal so code generation uses real coordinates.
            smoothed[0] = (start[0], start[1])
            smoothed[-1] = (resolved[-1][0], resolved[-1][1])
        return smoothed

    def path_length(self, path):
        total = 0.0
        for a, b in zip(path, path[1:]):
            total += math.hypot(b[0] - a[0], b[1] - a[1])
        return total

    def estimate_time(self, path):
        """Trapezoidal time estimate over the whole path.

        The robot accelerates to max velocity, cruises, then
        decelerates once. Short paths never reach max velocity.
        Returns seconds, or 0.0 for a path shorter than two points.
        """
        vmax = max(self.robot.max_velocity, 0.01)
        accel = max(self.robot.max_acceleration, 0.01)
        total_distance = self.path_length(path)
        if total_distance <= 0:
            return 0.0
        # Distance needed to reach vmax and stop again.
        d_accel = vmax * vmax / accel
        if total_distance >= d_accel:
            return total_distance / vmax + vmax / accel
        return 2.0 * math.sqrt(total_distance / accel)

    def downsample(self, path, spacing=0.5):
        """Keep waypoints about spacing apart, always keeping endpoints."""
        if len(path) < 3:
            return list(path)
        out = [path[0]]
        acc = 0.0
        for a, b in zip(path, path[1:]):
            acc += math.hypot(b[0] - a[0], b[1] - a[1])
            if acc >= spacing:
                out.append(b)
                acc = 0.0
        if out[-1] != path[-1]:
            out.append(path[-1])
        return out
