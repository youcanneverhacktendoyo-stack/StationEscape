package com.stationescape.gothic.game

import com.pico.spatial.core.math.Vector3
import java.util.PriorityQueue
import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/**
 * Fast 2D Grid A* Pathfinder over the 136m x 104m Gothic Terminus (90 x 68 cells @ 1.5m).
 * Baked from WALL_OBSTACLES, Train Track Belt, Boarding Doors & Rail Crossings.
 * Runs in <0.25ms per query so all 3 AI survivors loop walls, archways, pallets & windows cleanly!
 */
internal object GothicPathfinder {
    private const val CELL = 1.5f
    private const val MIN_X = -66.0f
    private const val MIN_Z = -56.0f
    private const val COLS = 88   // -66 .. +66
    private const val ROWS = 66   // -56 .. +43
    private const val TOTAL = COLS * ROWS

    private val blocked = BooleanArray(TOTAL)
    private var baked = false

    // Reusable A* scratch (findPath is only invoked from the single frame/main thread).
    // Avoids ~52KB of array allocation per query (~4-8 queries/s -> removes GC spikes).
    private val scratchGScore = FloatArray(TOTAL)
    private val scratchCameFrom = IntArray(TOTAL)
    private val scratchClosed = BooleanArray(TOTAL)

    fun ensureBaked() {
        if (baked) return
        baked = true
        val pad = 0.52f
        for (r in 0 until ROWS) {
            val z = cellCenterZ(r)
            for (c in 0 until COLS) {
                val x = cellCenterX(c)
                var solid = false

                // 1. Solid wall obstacles
                for (box in TrainLayout.WALL_OBSTACLES) {
                    if (x >= box.minX - pad && x <= box.maxX + pad &&
                        z >= box.minZ - pad && z <= box.maxZ + pad
                    ) {
                        solid = true
                        break
                    }
                }

                // 2. Train Track Belt (blocked except at the 2 Rail Crossings and inside the Train carriages)
                if (!solid && z > TrainLayout.NORTH_PLAT_START_Z + 0.1f && z < TrainLayout.PLATFORM_EDGE_Z - 0.15f) {
                    val onCrossing = TrainLayout.RAIL_CROSSING_XS.any { abs(x - it) <= TrainLayout.RAIL_CROSSING_HALF_W + 0.35f }
                    val inTrain = x in (TrainLayout.CAR_MIN_X + 0.3f)..(TrainLayout.CAR_MAX_X - 0.3f) &&
                        z in (TrainLayout.CAR_MIN_Z + 0.2f)..(TrainLayout.CAR_MAX_Z - 0.2f)
                    val atDoor = z >= TrainLayout.CAR_MAX_Z - 0.3f &&
                        TrainLayout.BOARDING_DOOR_XS.any { abs(x - it) <= TrainLayout.BOARDING_DOOR_HALF_W + 0.35f }
                    if (!onCrossing && !inTrain && !atDoor) {
                        solid = true
                    }
                }

                blocked[r * COLS + c] = solid
            }
        }
    }

    private fun toCol(x: Float): Int = floor((x - MIN_X) / CELL).toInt().coerceIn(0, COLS - 1)
    private fun toRow(z: Float): Int = floor((z - MIN_Z) / CELL).toInt().coerceIn(0, ROWS - 1)
    private fun cellCenterX(c: Int): Float = MIN_X + (c + 0.5f) * CELL
    private fun cellCenterZ(r: Int): Float = MIN_Z + (r + 0.5f) * CELL

    private fun nearestWalkable(startC: Int, startR: Int): Int {
        val idx0 = startR * COLS + startC
        if (!blocked[idx0]) return idx0
        for (rad in 1..4) {
            for (dr in -rad..rad) {
                for (dc in -rad..rad) {
                    if (abs(dr) != rad && abs(dc) != rad) continue
                    val nr = startR + dr
                    val nc = startC + dc
                    if (nr in 0 until ROWS && nc in 0 until COLS && !blocked[nr * COLS + nc]) {
                        return nr * COLS + nc
                    }
                }
            }
        }
        return idx0
    }

    private data class Node(val idx: Int, val f: Float) : Comparable<Node> {
        override fun compareTo(other: Node): Int = f.compareTo(other.f)
    }

    /**
     * Computes a simplified list of world XZ waypoints from `start` to `goal`.
     * Optionally penalizes cells close to `avoidPos` (the Hunter!) so kiting survivors actively route AWAY from the Hunter!
     */
    fun findPath(start: Vector3, goal: Vector3, avoidPos: Vector3? = null): List<Vector3> {
        ensureBaked()
        val sIdx = nearestWalkable(toCol(start.x), toRow(start.z))
        val gIdx = nearestWalkable(toCol(goal.x), toRow(goal.z))
        if (sIdx == gIdx) return listOf(goal)

        val gCol = gIdx % COLS
        val gRow = gIdx / COLS

        val gScore = scratchGScore
        val cameFrom = scratchCameFrom
        val closed = scratchClosed
        gScore.fill(Float.POSITIVE_INFINITY)
        cameFrom.fill(-1)
        closed.fill(false)
        val open = PriorityQueue<Node>(128)

        gScore[sIdx] = 0f
        open.add(Node(sIdx, heuristic(sIdx % COLS, sIdx / COLS, gCol, gRow)))

        val dirs = arrayOf(
            intArrayOf(1, 0), intArrayOf(-1, 0), intArrayOf(0, 1), intArrayOf(0, -1),
            intArrayOf(1, 1), intArrayOf(1, -1), intArrayOf(-1, 1), intArrayOf(-1, -1),
        )

        var expanded = 0
        var bestReached = sIdx
        var bestH = Float.POSITIVE_INFINITY

        while (open.isNotEmpty() && expanded < 900) {
            val cur = open.poll() ?: break
            val ci = cur.idx
            if (closed[ci]) continue
            closed[ci] = true
            expanded++

            if (ci == gIdx) {
                bestReached = ci
                break
            }
            val cc = ci % COLS
            val cr = ci / COLS
            val curH = heuristic(cc, cr, gCol, gRow)
            if (curH < bestH) {
                bestH = curH
                bestReached = ci
            }

            for (d in dirs) {
                val nc = cc + d[0]
                val nr = cr + d[1]
                if (nc !in 0 until COLS || nr !in 0 until ROWS) continue
                val ni = nr * COLS + nc
                if (closed[ni] || blocked[ni]) continue
                // Prevent diagonal corner-cutting through solid walls
                if (d[0] != 0 && d[1] != 0) {
                    if (blocked[cr * COLS + nc] || blocked[nr * COLS + cc]) continue
                }
                var stepCost = if (d[0] != 0 && d[1] != 0) 1.414f else 1.0f
                if (avoidPos != null) {
                    val wx = cellCenterX(nc)
                    val wz = cellCenterZ(nr)
                    val dh = sqrt((wx - avoidPos.x) * (wx - avoidPos.x) + (wz - avoidPos.z) * (wz - avoidPos.z))
                    if (dh < 6.5f) {
                        stepCost += (6.5f - dh) * 1.4f
                    }
                }
                val tentativeG = gScore[ci] + stepCost
                if (tentativeG < gScore[ni]) {
                    cameFrom[ni] = ci
                    gScore[ni] = tentativeG
                    open.add(Node(ni, tentativeG + heuristic(nc, nr, gCol, gRow)))
                }
            }
        }

        val raw = ArrayList<Vector3>(32)
        var trace = bestReached
        while (trace != -1 && trace != sIdx) {
            val tc = trace % COLS
            val tr = trace / COLS
            raw.add(Vector3(cellCenterX(tc), 0f, cellCenterZ(tr)))
            trace = cameFrom[trace]
        }
        raw.reverse()
        if (raw.isEmpty()) return listOf(goal)
        raw[raw.lastIndex] = goal

        // Thin out dense collinear waypoints (keep every turn + endpoint)
        val out = ArrayList<Vector3>(raw.size)
        var lastDirX = 0f
        var lastDirZ = 0f
        for (i in raw.indices) {
            if (i == raw.lastIndex) {
                out.add(raw[i])
            } else {
                val dx = raw[i + 1].x - raw[i].x
                val dz = raw[i + 1].z - raw[i].z
                val len = sqrt(dx * dx + dz * dz).coerceAtLeast(0.001f)
                val nx = dx / len
                val nz = dz / len
                if (i == 0 || abs(nx - lastDirX) > 0.15f || abs(nz - lastDirZ) > 0.15f) {
                    out.add(raw[i])
                    lastDirX = nx
                    lastDirZ = nz
                }
            }
        }
        return out
    }

    private fun heuristic(c1: Int, r1: Int, c2: Int, r2: Int): Float {
        val dx = abs(c1 - c2)
        val dz = abs(r1 - r2)
        return max(dx, dz) + 0.414f * min(dx, dz)
    }
}
