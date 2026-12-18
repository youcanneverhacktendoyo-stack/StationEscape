package com.stationescape.gothic.game

import kotlin.math.sqrt

/**
 * Kinematic collision layer for the world-rig comfort locomotion.
 *
 * The game moves a logical hunter position ([com.stationescape.gothic.game.GameEngine] playerPos)
 * and translates/rotates the whole world rig around it, so PICO SDK rigid-body physics do not
 * apply here (a PhysicsWorldComponent would be dragged by the rig every frame). Instead movement
 * is resolved against:
 *  - tuned gameplay AABBs in [TrainLayout.WALL_OBSTACLES] (kiting ruins / kiosks),
 *  - the train-track belt & pallets inside GameEngine.resolveMovement,
 *  - the round columns / lamp posts / landmarks / interactive props below,
 *  - soft body separation between the hunter and the 3 AI survivors.
 *
 * Coordinates are the same glTF/station meters used by [TrainLayout] and the Blender builders.
 */
internal data class CircleObstacle(val x: Float, val z: Float, val r: Float)

internal object GameCollision {
    const val HUNTER_RADIUS = 0.34f
    const val SURVIVOR_RADIUS = 0.30f

    /**
     * Round / thin architecture that blocks BOTH the hunter and AI survivors.
     * Coordinates mirror the cast-iron columns and lamp posts emitted by
     * GothicStation/blender/build_station.py.
     */
    val ARCH_CIRCLES: List<CircleObstacle> = buildList {
        // Grand Hall fluted iron columns: bay_zs = [-8.2,-4.1,0,4.1,8.2], half_span = 11.3
        for (bz in floatArrayOf(-8.2f, -4.1f, 0.0f, 4.1f, 8.2f)) {
            add(CircleObstacle(-11.3f, bz, 0.50f))
            add(CircleObstacle(11.3f, bz, 0.50f))
        }
        // Platform canopy columns at z = -14.8, x = -18..18 step 6 (octagonal stone plinth r~0.32)
        for (cx in -18..18 step 6) add(CircleObstacle(cx.toFloat(), -14.8f, 0.34f))
        // Receding gas lamp posts at z = -16.1, x = -18..18 step 4.5 (base r~0.18)
        for (lx in floatArrayOf(-18.0f, -13.5f, -9.0f, -4.5f, 0.0f, 4.5f, 9.0f, 13.5f, 18.0f)) {
            add(CircleObstacle(lx, -16.1f, 0.22f))
        }
        // Low octagonal fountain inside the Grand Hall (gh_fnt basin at (0,-2.5), r~1.05)
        add(CircleObstacle(0.0f, -2.5f, 1.02f))
        // South Fog-Plaza tiered fountain (sp_fnt at (0,26), basin r~3.1 -> solid core 2.2)
        add(CircleObstacle(0.0f, 26.0f, 2.15f))
        // North railyard Victorian water tower (ny_wt at (-26,-46), tank r2.8)
        add(CircleObstacle(-26.0f, -46.0f, 2.45f))
        // West coal-foundry twin iron silos (fw_silo at (-60.5,-20) / (-56.5,-20), r1.8)
        add(CircleObstacle(-60.5f, -20.0f, 1.70f))
        add(CircleObstacle(-56.5f, -20.0f, 1.70f))
    }

    /**
     * Interactive / gameplay props that are solid for the HUNTER only.
     *
     * Survivors navigate these through their FSM + A* and must be able to stand at / use them,
     * so their movement resolver uses [ARCH_CIRCLES] alone; the hunter gets the full set so the
     * first-person body cannot walk through a cipher machine, chair, gate or trolley.
     */
    val HUNTER_PROP_CIRCLES: List<CircleObstacle> = buildList {
        TrainLayout.CIPHER_POSITIONS.forEach { add(CircleObstacle(it.x, it.z, 0.60f)) }
        TrainLayout.CHAIR_SPECS.filterNot { it.isBuiltInVault }.forEach {
            add(CircleObstacle(it.pos.x, it.pos.z, 0.52f))
        }
        TrainLayout.VAULT_WINDOWS.forEach { add(CircleObstacle(it.pos.x, it.pos.z, 0.50f)) }
        TrainLayout.EXIT_GATES.forEach { add(CircleObstacle(it.pos.x, it.pos.z, 1.05f)) }
        add(CircleObstacle(TrainLayout.TROLLEY_X, TrainLayout.TROLLEY_OPEN_Z, 0.52f))
        add(CircleObstacle(TrainLayout.STEAM_WORK_POS.x, TrainLayout.STEAM_WORK_POS.z, 0.34f))
        // West freight cargo crate stack (wf_crate_1/2 around (-18.1,2.1))
        add(CircleObstacle(-18.1f, 2.1f, 1.05f))
        // Freight yard iron gantry legs (wf_crane at x=-28.5/-18.5, z=-3.5)
        add(CircleObstacle(-28.5f, -3.5f, 0.34f))
        add(CircleObstacle(-18.5f, -3.5f, 0.34f))
        // North railyard signal gantry legs (ny_gantry at x=-12/12, z=-35)
        add(CircleObstacle(-12.0f, -35.0f, 0.40f))
        add(CircleObstacle(12.0f, -35.0f, 0.40f))
    }

    /** Push a moving circle (center x,z, radius) out of static circle colliders. */
    fun resolveCircles(x0: Float, z0: Float, radius: Float, circles: List<CircleObstacle>): Pair<Float, Float> {
        var x = x0
        var z = z0
        for (c in circles) {
            val dx = x - c.x
            val dz = z - c.z
            val minDist = radius + c.r
            val d2 = dx * dx + dz * dz
            if (d2 < minDist * minDist) {
                if (d2 > 1e-8f) {
                    val d = sqrt(d2)
                    val push = minDist - d
                    x += dx / d * push
                    z += dz / d * push
                } else {
                    // Degenerate centre-inside-centre case: resolve along +X.
                    x = c.x + minDist
                }
            }
        }
        return x to z
    }

    /**
     * Equal-mass soft body separation for all actors (AI survivors + hunter).
     * Mutates [xs]/[zs] in place; [rs] are the per-actor body radii.
     */
    fun separateBodies(xs: FloatArray, zs: FloatArray, rs: FloatArray) {
        val n = xs.size
        for (i in 0 until n) {
            for (j in i + 1 until n) {
                val dx = xs[j] - xs[i]
                val dz = zs[j] - zs[i]
                val minDist = rs[i] + rs[j]
                val d2 = dx * dx + dz * dz
                if (d2 < minDist * minDist) {
                    if (d2 > 1e-8f) {
                        val d = sqrt(d2)
                        val overlap = (minDist - d) * 0.5f
                        val ux = dx / d
                        val uz = dz / d
                        xs[i] -= ux * overlap
                        zs[i] -= uz * overlap
                        xs[j] += ux * overlap
                        zs[j] += uz * overlap
                    } else {
                        xs[j] += minDist
                    }
                }
            }
        }
    }
}
