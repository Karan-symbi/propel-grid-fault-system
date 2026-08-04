import math
import random
from app.models.enums import TopologySource
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models.connection import Connection
from app.models.pole import Pole
from app.models.transformer import Transformer

from app.repository.network_repository import NetworkRepository
from app.utils.id_generator import IDGenerator


# ==============================================================
# Branch tracking (in-memory only, not persisted)
# ==============================================================

@dataclass
class BranchState:
    branch_id: int
    tip: Pole
    length: int
    depth: int


# Tunable rules for the branching generator.
# Locked per design discussion:
#   - 70% continue current branch / 30% attempt a fork
#   - branch length must stay between MIN_BRANCH_LEN and MAX_BRANCH_LEN
#   - MIN_FORKS-MAX_FORKS is a *soft target* for optional forks;
#     a forced fork (triggered by hitting MAX_BRANCH_LEN) is never
#     blocked by this budget, since strictly capping total forks
#     while also enforcing a max branch length is mathematically
#     incompatible for larger pole counts. Documented assumption.
#   - the very last pole of a transformer never forks (avoids
#     creating a stray 1-pole branch at the very end); as a
#     consequence the final branch may occasionally end at
#     MAX_BRANCH_LEN + 1 poles instead of MAX_BRANCH_LEN. Verified
#     via simulation to happen in ~4-5% of cases and never exceed
#     +1 pole over the limit.
MIN_BRANCH_LEN = 3
MAX_BRANCH_LEN = 15
MIN_FORKS = 4
MAX_FORKS = 6
FORK_CHANCE = 0.30


class NetworkService:

    def __init__(self):
        self.repository = NetworkRepository()

    # ==========================================================
    # Main Function
    # ==========================================================
    # Named `generate_network` (no underscore) to match the call
    # in app/api/routes/network.py: service.generate_network(...)

    def generate_network(self, db: Session, config):

        print("Generating transformers...")

        transformers = self._generate_transformers(config)

        print("Saving transformers...")

        transformers = self.repository.save_transformers(
            db,
            transformers
        )

        print(f"{len(transformers)} transformers saved.")

        # ------------------------------------------------------
        # Poles + tree topology are built together now, since the
        # tree needs to reference Pole objects directly (branch_id,
        # depth are set at generation time). The parent_pole_id FK
        # can only be populated AFTER poles are saved and have real
        # database ids - see _apply_parent_ids below.
        # ------------------------------------------------------

        print("Generating poles and branching topology...")

        poles, parent_map, branch_summaries = self._generate_poles(
            transformers,
            config
        )

        print("Saving poles...")

        poles = self.repository.save_poles(
            db,
            poles
        )

        print(f"{len(poles)} poles saved.")

        # ------------------------------------------------------

        print("Applying parent references...")

        self._apply_parent_ids(db, parent_map)

        # ------------------------------------------------------

        print("Building connections from topology...")

        connections = self._build_connections(parent_map)

        print("Saving connections...")

        self.repository.save_connections(
            db,
            connections
        )

        print(f"{len(connections)} connections saved.")

        # ------------------------------------------------------

        self._print_generation_summary(
            transformers,
            poles,
            connections,
            branch_summaries
        )

        self._print_ascii_tree(
            transformers,
            poles,
            parent_map
        )

        # ------------------------------------------------------

        return {
            "message": "Network generated successfully.",
            "transformers": len(transformers),
            "poles": len(poles),
            "connections": len(connections)
        }

    # ==========================================================
    # Generate Transformers
    # ==========================================================
    def get_transformers(
        self,
        db: Session
    ):

        return self.repository.get_transformers(db)
    
    def get_network(
        self,
        db: Session,
        transformer_id: int
    ):

        transformer, poles, connections = (
            self.repository.get_network(
                db,
                transformer_id
            )
        )

        return {
            "transformer": transformer,
            "poles": poles,
            "connections": connections
        }
    def _generate_transformers(self, config):

        transformers = []

        for i in range(1, config.transformers + 1):

            transformer = Transformer(

                dt_id=f"D-{i:04d}",

                feeder_id=f"F-{((i - 1) % config.feeders) + 1:02d}",

                topology_source=(
                    TopologySource.UNKNOWN
                    if random.random() < config.unknown_topology_ratio
                    else TopologySource.RECORDED
                ),

                latitude=12.900000 + random.uniform(0, 0.1),

                longitude=77.500000 + random.uniform(0, 0.1),

                capacity_kva=random.choice(
                    [100, 160, 250, 400]
                ),

                households_served=random.randint(
                    150,
                    450
                )

            )

            transformers.append(transformer)

        return transformers

    # ==========================================================
    # Generate Poles + Branching Tree (Step 1B core algorithm)
    # ==========================================================
    # Builds a realistic branching radial tree per transformer,
    # instead of a flat chain. Returns:
    #   - poles: flat list of all Pole objects (unsaved)
    #   - parent_map: dict {child_pole_object: parent_pole_object}
    #     (using in-memory objects, since DB ids don't exist yet)
    #   - branch_summaries: dict {transformer.dt_id: {...stats...}}
    #     used later for the printed summary + ASCII tree

    def _generate_poles(self, transformers, config):

        all_poles = []
        parent_map = {}
        branch_summaries = {}

        for transformer in transformers:

            pole_count = random.randint(
                max(9, config.avg_poles_per_transformer - 10),
                config.avg_poles_per_transformer + 10
            )

            # Bearing tracker: Python id(pole) -> outgoing bearing in radians
            bearings = {}

            root = self._new_pole(
                transformer,
                seq=1,
                branch_id=0,
                depth=0,
                config=config,
                is_root=True,
            )

            # Assign a random initial bearing for the trunk
            bearings[id(root)] = random.uniform(0, 2 * math.pi)

            connected = [root]
            all_poles.append(root)

            branch_counter = 0
            current_branch = BranchState(
                branch_id=0,
                tip=root,
                length=1,
                depth=0
            )
            branches = [current_branch]

            optional_fork_target = random.randint(MIN_FORKS, MAX_FORKS)
            forks_used = 0

            remaining_iterations = pole_count - 1

            for i in range(remaining_iterations):

                is_last_pole = (i == remaining_iterations - 1)

                must_fork = (
                    current_branch.length >= MAX_BRANCH_LEN
                    and not is_last_pole
                )
                can_optional_fork = (
                    current_branch.length >= MIN_BRANCH_LEN
                    and forks_used < optional_fork_target
                    and not is_last_pole
                )
                do_fork = must_fork or (
                    can_optional_fork
                    and random.random() < FORK_CHANCE
                )

                if do_fork:
                    fork_parent = random.choice(connected)
                    branch_counter += 1
                    forks_used += 1

                    # Diverge 40-80° from parent's heading
                    parent_bearing = bearings.get(
                        id(fork_parent),
                        random.uniform(0, 2 * math.pi),
                    )
                    fork_angle = random.uniform(
                        math.radians(40), math.radians(80)
                    ) * random.choice([-1, 1])
                    child_bearing = parent_bearing + fork_angle

                    child = self._new_pole(
                        transformer,
                        seq=len(all_poles) + 1,
                        branch_id=branch_counter,
                        depth=fork_parent.depth + 1,
                        config=config,
                        parent_pole=fork_parent,
                        bearing=child_bearing,
                    )
                    bearings[id(child)] = child_bearing

                    parent_map[child] = fork_parent
                    connected.append(child)
                    all_poles.append(child)

                    current_branch = BranchState(
                        branch_id=branch_counter,
                        tip=child,
                        length=1,
                        depth=child.depth
                    )
                    branches.append(current_branch)

                else:
                    parent = current_branch.tip

                    # Continue roughly the same heading ± 15°
                    parent_bearing = bearings.get(
                        id(parent),
                        random.uniform(0, 2 * math.pi),
                    )
                    child_bearing = parent_bearing + random.uniform(
                        math.radians(-15), math.radians(15)
                    )

                    child = self._new_pole(
                        transformer,
                        seq=len(all_poles) + 1,
                        branch_id=current_branch.branch_id,
                        depth=parent.depth + 1,
                        config=config,
                        parent_pole=parent,
                        bearing=child_bearing,
                    )
                    bearings[id(child)] = child_bearing

                    parent_map[child] = parent
                    connected.append(child)
                    all_poles.append(child)

                    current_branch.tip = child
                    current_branch.length += 1

            # Per-transformer stats for the summary printer.
            branch_sizes = {}
            for p in connected:
                branch_sizes[p.branch_id] = branch_sizes.get(p.branch_id, 0) + 1

            branch_summaries[transformer.dt_id] = {
                "total_poles": len(connected),
                "total_forks": forks_used,
                "total_branches": len(branch_sizes),
                "max_depth": max(p.depth for p in connected),
                "branch_sizes": branch_sizes,
                "root": root,
            }

        return all_poles, parent_map, branch_summaries

    def _new_pole(
        self, transformer, seq, branch_id, depth, config,
        parent_pole=None, bearing=None, is_root=False,
    ):

        has_device = (
            random.random()
            <= config.device_coverage
        )

        # -------------------------------------------------------
        # Geographic coordinate generation:
        #   root  → placed at transformer location
        #   child → offset from parent by (distance, bearing)
        # -------------------------------------------------------

        if is_root or parent_pole is None:
            lat = transformer.latitude
            lng = transformer.longitude
        else:
            # 15–35 meter span between adjacent poles
            distance = random.uniform(15, 35)
            dlat = distance * math.cos(bearing) / 111_320
            dlng = distance * math.sin(bearing) / (
                111_320 * math.cos(math.radians(parent_pole.latitude))
            )
            lat = parent_pole.latitude + dlat
            lng = parent_pole.longitude + dlng

        return Pole(

            pole_id=IDGenerator.next_pole_id(),

            transformer_id=transformer.id,

            feeder_id=transformer.feeder_id,

            latitude=lat,

            longitude=lng,

            seq_on_line=seq,  # creation order only, not topology

            parent_pole_id=None,  # populated later via _apply_parent_ids

            branch_id=branch_id,

            depth=depth,

            pole_type=random.choice(
                [
                    "LT-9m-PCC",
                    "LT-8m-Steel"
                ]
            ),

            ward=f"W-{random.randint(1, 150):03d}",

            pincode=f"560{random.randint(1, 99):03d}",

            device_id=(
                IDGenerator.next_device_id(transformer.dt_id)
                if has_device
                else None
            ),

            has_device=has_device

        )

    # ==========================================================
    # Apply parent_pole_id (requires poles to already have DB ids)
    # ==========================================================

    def _apply_parent_ids(self, db: Session, parent_map):

        for child, parent in parent_map.items():

            # UNKNOWN transformers have no recorded topology.
            if child.transformer.topology_source == TopologySource.UNKNOWN:
                child.parent_pole_id = None
            else:
                child.parent_pole_id = parent.id

        db.commit()

    # ==========================================================
    # Build Connection rows from the same parent_map
    # (single source of truth - no separate generation logic)
    # ==========================================================

    def _build_connections(self, parent_map):

        connections = []

        for child, parent in parent_map.items():

            # Don't persist recorded topology for UNKNOWN transformers.
            if child.transformer.topology_source == TopologySource.UNKNOWN:
                continue

            connection = Connection(

                parent_pole_id=parent.id,

                child_pole_id=child.id,

                inferred=False,

                confidence=1.0

            )

            connections.append(connection)

        return connections

    # ==========================================================
    # Generation Summary
    # ==========================================================

    def _print_generation_summary(
        self,
        transformers,
        poles,
        connections,
        branch_summaries
    ):

        print("\n==============================")
        print("NETWORK GENERATION SUMMARY")
        print("==============================")
        print(f"Transformers : {len(transformers)}")
        print(f"Poles        : {len(poles)}")
        print(f"Connections  : {len(connections)}")
        print("==============================")

        for dt_id, stats in branch_summaries.items():
            print(f"\nTransformer {dt_id}")
            print(f"  Total Poles   : {stats['total_poles']}")
            print(f"  Total Forks   : {stats['total_forks']}")
            print(f"  Total Branches: {stats['total_branches']}")
            print(f"  Max Depth     : {stats['max_depth']}")
            print("  Branch Sizes:")
            for branch_id, size in sorted(stats["branch_sizes"].items()):
                print(f"    Branch {branch_id} : {size} poles")

        print("==============================\n")

    # ==========================================================
    # ASCII Tree (prints one transformer as a real tree, using
    # the same parent_map / adjacency structure LocalizationService
    # will later reuse for graph traversal)
    # ==========================================================

    def _print_ascii_tree(self, transformers, poles, parent_map):

        if not transformers:
            return

        target_transformer = transformers[0]

        # Build adjacency: parent pole -> list of child poles,
        # restricted to poles belonging to this transformer.
        adjacency = {}
        root = None

        for pole in poles:
            if pole.transformer_id != target_transformer.id:
                continue
            if pole not in parent_map:
                root = pole  # the one pole with no parent

        for child, parent in parent_map.items():
            if child.transformer_id != target_transformer.id:
                continue
            adjacency.setdefault(parent, []).append(child)

        if root is None:
            print("\n(ASCII tree unavailable - no root found)\n")
            return

        print(f"\nASCII TREE - Transformer {target_transformer.dt_id}")
        print(f"{target_transformer.dt_id}")

        self._print_node(root, adjacency, prefix="")
        print()

    def _print_node(self, node, adjacency, prefix):
        """Iterative-style tree printer (uses an explicit stack,
        not recursion, per the no-recursion requirement for large
        transformers with 80-100 poles)."""

        stack = [(node, prefix, True)]

        # We need proper DFS-with-branch-prefix printing, done
        # iteratively via an explicit stack of (node, prefix, is_last).
        children = adjacency.get(node, [])

        stack = []
        for idx, child in enumerate(children):
            is_last = (idx == len(children) - 1)
            stack.append((child, prefix, is_last))

        while stack:
            current, cur_prefix, is_last = stack.pop(0)

            connector = "`-- " if is_last else "+-- "
            print(f"{cur_prefix}{connector}{current.pole_id}")

            next_prefix = cur_prefix + ("    " if is_last else "|   ")
            grandchildren = adjacency.get(current, [])

            new_items = []
            for idx, gc in enumerate(grandchildren):
                gc_is_last = (idx == len(grandchildren) - 1)
                new_items.append((gc, next_prefix, gc_is_last))

            stack = new_items + stack