package com.stationescape.gothic.game

import com.pico.spatial.core.math.Color4
import com.pico.spatial.core.math.Vector3

object GothicPalette {
    val BRASS = rgb(0xD6B463)
    val GASLIGHT = rgb(0xFFC46B)
    val SIGNAL_RED = rgb(0xD93829)
    val SIGNAL_GREEN = rgb(0x3EB868)
    val MOONLIGHT = rgb(0x96B8DC)
    val RED_LANTERN = rgb(0xE83222)
    val FIREBOX = rgb(0xFF6B24)
    val CREAM = rgb(0xEDE2CA)

    fun rgb(hex: Int, alpha: Float = 1f): Color4 = Color4(
        ((hex shr 16) and 0xFF) / 255f,
        ((hex shr 8) and 0xFF) / 255f,
        (hex and 0xFF) / 255f,
        alpha,
    )
}

data class WallBox(val minX: Float, val maxX: Float, val minZ: Float, val maxZ: Float)

data class VaultWindowSpec(
    val id: Int,
    val name: String,
    val pos: Vector3,
    val yawDeg: Float,
)

data class PalletSpec(
    val id: Int,
    val name: String,
    val pos: Vector3,
    val yawDeg: Float,
)

data class ChairSpec(
    val id: Int,
    val name: String,
    val pos: Vector3,
    val depositPos: Vector3,
    val yawDeg: Float,
    val isBuiltInVault: Boolean = false,
)

data class ExitGateSpec(
    val id: Int,
    val name: String,
    val pos: Vector3,
)

/**
 * Full-Scale 72m x 42m Victorian Gothic Terminus — 5 Interconnected Identity V Districts!
 * Aligned 1:1 with Blender `build_carriages.py`, `build_station.py`, and `build_expansion.py`.
 */
object TrainLayout {
    // MASSIVE Full-Scale Identity V Gothic Terminus (132m x 98m = 12,936 m^2!)
    const val WORLD_MIN_X = -65.5f
    const val WORLD_MAX_X = 65.5f
    const val WORLD_MIN_Z = -55.5f
    const val WORLD_MAX_Z = 41.5f

    // Legacy Hall / Platform / Train coordinates (kept aligned with Blender GLBs)
    const val HALL_HALF_W = 11.2f
    const val HALL_FRONT_Z = 4.8f
    const val ARCHWAY_Z = -9.0f
    const val ARCHWAY_HALF_W = 3.4f

    const val PLATFORM_HALF_W = 35.8f
    const val PLATFORM_EDGE_Z = -17.1f
    const val NORTH_PLAT_START_Z = -23.0f

    // 2 Wooden Pedestrian Rail Crossings connecting Platform 1 <-> North Platform 2!
    val RAIL_CROSSING_XS = floatArrayOf(-14.2f, 22.0f)
    const val RAIL_CROSSING_HALF_W = 1.85f

    // 4 Connected Walk-Through Carriages along Z = -19.2
    const val TRACK_Z = -19.2f
    const val CAR_FLOOR_Y = 0.12f
    const val CAR_MIN_Z = -20.35f
    const val CAR_MAX_Z = -18.05f
    const val CAR_MIN_X = -10.35f
    const val CAR_MAX_X = 18.65f
    const val GANGWAY_HALF_W = 0.52f

    const val CAR4_END_X = -4.0f
    const val CAR3_END_X = 4.0f
    const val CAR2_END_X = 11.6f

    val BOARDING_DOOR_XS = floatArrayOf(-7.8f, 0.0f, 7.8f, 15.4f)
    const val BOARDING_DOOR_HALF_W = 0.95f

    // Hunter spawns on open Platform 1 facing the 4-Carriage Train & full Terminus!
    const val PLAYER_START_X = 0.0f
    const val PLAYER_START_Z = -13.2f
    const val PLAYER_START_YAW = 165f
    const val PLAYER_EYE_Y = 1.62f
    const val PLAYER_SPEED = 2.45f
    const val TURN_SNAP_DEG = 30f
    const val TURN_COOLDOWN = 0.36f

    // 7 Identity V Cipher Machines across the 132m x 98m Terminus (Decode 5 to power the 2 Exit Gates!)
    const val CIPHERS_TO_POWER_GATES = 5
    val CIPHER_POSITIONS = arrayOf(
        Vector3(-25.5f, 0f, -5.5f),                    // 0: West Freight Yard
        Vector3(-50.0f, 0f, -10.5f),                   // 1: Far-West Coal Foundry
        Vector3(0.0f, 0f, -6.6f),                     // 2: Gothic Grand Hall (open south-central aisle; was wedged at -6.8,-5.8 behind the west kiosk)
        Vector3(23.5f, 0f, -11.2f),                    // 3: East Clocktower Courtyard
        Vector3(50.5f, 0f, -6.0f),                     // 4: Far-East Moonlit Cemetery
        Vector3(4.0f, 0f, -41.5f),                     // 5: North Railyard Signal Tower
        Vector3(-8.5f, 0f, 27.5f),                     // 6: South Foggy Terminus Plaza
    )
    val CIPHER_NAMES = arrayOf(
        "西货运场密码机",
        "西炼煤工坊密码机",
        "中央大厅密码机",
        "东钟楼花园密码机",
        "东月光墓园密码机",
        "北调车塔密码机",
        "南雾钟广场密码机",
    )

    // 8 Identity V Rocket / Detention Chairs across all 6 Districts!
    val CHAIR_SPECS = listOf(
        ChairSpec(0, "3号邮车狂欢铁室", Vector3(-2.45f, CAR_FLOOR_Y, TRACK_Z - 0.72f), Vector3(-2.15f, CAR_FLOOR_Y, TRACK_Z + 0.35f), 0f, isBuiltInVault = true),
        ChairSpec(1, "中央大厅狂欢椅", Vector3(3.2f, 0f, 2.0f), Vector3(3.2f, 0f, 1.0f), 180f),
        ChairSpec(2, "西货运场狂欢椅", Vector3(-29.5f, 0f, -3.5f), Vector3(-28.4f, 0f, -3.5f), 90f),
        ChairSpec(3, "西煤坊狂欢椅", Vector3(-54.0f, 0f, 4.0f), Vector3(-52.8f, 0f, 4.0f), 90f),
        ChairSpec(4, "东花园狂欢椅", Vector3(29.5f, 0f, 1.5f), Vector3(28.4f, 0f, 1.5f), -90f),
        ChairSpec(5, "东墓园狂欢椅", Vector3(54.0f, 0f, 5.0f), Vector3(52.8f, 0f, 5.0f), -90f),
        ChairSpec(6, "北调车场狂欢椅", Vector3(-8.5f, 0f, -44.0f), Vector3(-8.5f, 0f, -42.8f), 0f),
        ChairSpec(7, "南广场狂欢椅", Vector3(12.0f, 0f, 26.5f), Vector3(12.0f, 0f, 25.3f), 180f),
    )

    // 10 Outdoor Wooden Pallet Choke Points (+ Car 2 Dining Trolley = 11 total Pallets!)
    val PALLET_SPECS = listOf(
        PalletSpec(0, "西货运北板区", Vector3(-24.2f, 0f, -9.5f), 90f),
        PalletSpec(1, "西货运南板区", Vector3(-21.2f, 0f, 2.0f), 90f),
        PalletSpec(2, "西煤坊废墟板区", Vector3(-46.5f, 0f, -4.0f), 90f),
        PalletSpec(3, "西煤坊仓库板区", Vector3(-54.0f, 0f, -15.5f), 0f),
        PalletSpec(4, "东花园北板区", Vector3(21.4f, 0f, -3.5f), 90f),
        PalletSpec(5, "东花园南板区", Vector3(23.8f, 0f, 4.0f), 90f),
        PalletSpec(6, "东墓园拱门板区", Vector3(46.0f, 0f, -2.0f), 90f),
        PalletSpec(7, "大厅检票口板区", Vector3(-2.6f, 0f, -2.5f), 90f),
        PalletSpec(8, "北调车场板区", Vector3(12.5f, 0f, -38.0f), 0f),
        PalletSpec(9, "南广场喷泉板区", Vector3(4.5f, 0f, 24.0f), 90f),
    )

    // 7 Identity V Gothic Vault Windows (翻窗博弈 + 隔窗恐惧震慑!)
    val VAULT_WINDOWS = listOf(
        VaultWindowSpec(0, "中央大厅花窗", Vector3(5.2f, 0f, -6.4f), 0f),
        VaultWindowSpec(1, "西货运废墟花窗", Vector3(-26.5f, 0f, -6.8f), 0f),
        VaultWindowSpec(2, "西煤坊高窗", Vector3(-48.5f, 0f, 6.5f), 0f),
        VaultWindowSpec(3, "东花园钟楼花窗", Vector3(21.0f, 0f, -8.5f), 0f),
        VaultWindowSpec(4, "东墓园礼拜堂花窗", Vector3(49.5f, 0f, 8.0f), 0f),
        VaultWindowSpec(5, "北调车塔花窗", Vector3(0.5f, 0f, -38.5f), 0f),
        VaultWindowSpec(6, "南广场拱廊花窗", Vector3(-14.0f, 0f, 24.0f), 0f),
    )

    // 2 Distant Powered Exit Gates (South Plaza Grand Gate & North Railyard Gate)
    val EXIT_GATES = listOf(
        ExitGateSpec(0, "南广场大门电闸", Vector3(0.0f, 0f, 40.5f)),
        ExitGateSpec(1, "北调车场大门电闸", Vector3(0.0f, 0f, -54.5f)),
    )

    // Interactive Dining Trolley Barricade in Car 2
    const val TROLLEY_X = 7.8f
    const val TROLLEY_OPEN_Z = TRACK_Z - 1.08f
    const val TROLLEY_BLOCKED_Z = TRACK_Z

    // Car 3 Vault & Car 4 Valve (legacy refs)
    val DETENTION_VAULT_POS = Vector3(-2.45f, CAR_FLOOR_Y, TRACK_Z - 0.72f)
    val DETENTION_DEPOSIT_POS = Vector3(-2.15f, CAR_FLOOR_Y, TRACK_Z + 0.35f)
    val STEAM_VALVE_POS = Vector3(-10.42f, CAR_FLOOR_Y + 1.25f, TRACK_Z)
    val STEAM_WORK_POS = Vector3(-9.55f, CAR_FLOOR_Y, TRACK_Z)

    val PARLOR_HIDING_SPOTS = arrayOf(
        Vector3(13.2f, CAR_FLOOR_Y, TRACK_Z - 0.92f),
        Vector3(17.4f, CAR_FLOOR_Y, TRACK_Z - 0.92f),
        Vector3(13.2f, CAR_FLOOR_Y, TRACK_Z + 0.92f),
    )

    // Solid Kiting Wall AABBs aligned with Blender `build_expansion.py`
    val WALL_OBSTACLES = listOf(
        // West Freight Yard ruins & crates
        WallBox(-29.3f, -23.7f, -12.5f, -11.5f),
        WallBox(-29.5f, -28.5f, -12.2f, -6.2f),
        WallBox(-22.3f, -21.3f, -12.1f, -6.9f),
        WallBox(-30.3f, -23.7f, 3.0f, 4.0f),
        WallBox(-24.5f, -23.5f, -2.4f, 3.4f),
        WallBox(-19.5f, -16.9f, 0.9f, 3.5f),
        // East Courtyard signal house, clocktower & stone loops
        WallBox(25.6f, 31.4f, -14.5f, -9.5f),
        WallBox(29.5f, 34.5f, 3.0f, 8.0f),
        WallBox(18.0f, 24.0f, -9.0f, -8.0f),
        WallBox(17.7f, 18.7f, -8.3f, -2.7f),
        WallBox(24.0f, 25.0f, -6.0f, -1.0f),
        WallBox(20.0f, 21.0f, 1.2f, 6.8f),
        WallBox(26.5f, 27.5f, 1.2f, 6.8f),
        // Grand Hall solid wall piers (leaving 7.6m Platform Arch, 8.4m West/East Arches & twin 5.5m South Arches 100% open!)
        WallBox(-12.4f, -3.9f, -9.4f, -8.7f),
        WallBox(3.9f, 12.4f, -9.4f, -8.7f),
        WallBox(-12.45f, -11.85f, -9.2f, -4.25f),
        WallBox(-12.45f, -11.85f, 4.25f, 9.2f),
        WallBox(11.85f, 12.45f, -9.2f, -4.25f),
        WallBox(11.85f, 12.45f, 4.25f, 9.2f),
        WallBox(-4.6f, 4.6f, 8.75f, 9.45f),
        // Grand Hall ticket kiosk & islands
        WallBox(-5.7f, -4.7f, -5.0f, 0.0f),
        WallBox(4.7f, 5.7f, -5.0f, 0.0f),
        WallBox(-1.3f, 1.3f, -3.8f, -1.2f),
        // North Platform 2 & Signal Tower Railyard ruins
        WallBox(-2.9f, 10.9f, -30.5f, -29.5f),
        WallBox(-21.6f, -15.4f, -27.7f, -26.7f),
        WallBox(21.4f, 27.6f, -27.7f, -26.7f),
        WallBox(-14.0f, -6.0f, -42.5f, -41.5f),
        WallBox(14.0f, 22.0f, -42.5f, -41.5f),
        // Far-West Coal Foundry ruins & coal bunkers
        WallBox(-55.0f, -45.0f, -14.5f, -13.5f),
        WallBox(-55.5f, -54.5f, -14.0f, -4.0f),
        WallBox(-44.5f, -43.5f, -2.0f, 9.0f),
        // Far-East Moonlit Cemetery mausoleum & hedge loops
        WallBox(44.0f, 54.0f, -12.5f, -11.5f),
        WallBox(53.5f, 54.5f, -12.0f, -2.0f),
        WallBox(43.5f, 44.5f, 1.0f, 11.0f),
        // South Foggy Terminus Plaza monument & carriage arcades
        WallBox(-3.5f, 3.5f, 23.0f, 29.0f),
        WallBox(-18.5f, -10.5f, 20.0f, 21.0f),
        WallBox(10.5f, 18.5f, 20.0f, 21.0f),
    )

    // 3 Survivors spawn spread out across the full Terminus (just like Identity V!)
    val ESCAPEE_SPAWNS = arrayOf(
        Vector3(-44.0f, 0f, -8.0f),            // Newsboy in Far-West Coal Foundry
        Vector3(46.0f, 0f, -5.0f),             // Schoolmistress in Far-East Moonlit Cemetery
        Vector3(2.0f, 0f, -39.0f),             // Boxer in North Railyard Signal Tower
    )

    const val BRIEFING_SECONDS = 3.5f
    const val ROUND_TIME_LIMIT_SECONDS = 300f

    fun districtIndexFor(pos: Vector3): Int = when {
        pos.z < -22.2f -> 4                                 // 北2号站台
        pos.z < PLATFORM_EDGE_Z - 0.25f -> 1                // 午夜专列车厢
        pos.x < -13.5f -> 0                                 // 西货运场
        pos.x > 13.5f -> 3                                  // 东钟楼花园
        else -> 2                                           // 中央大厅 / 1号站台
    }

    fun zoneNameFor(pos: Vector3): String = when {
        pos.z < -33.0f -> "北侧 · 调车塔与北大门"
        pos.z < -22.2f -> "北 2号站台 · 调车场"
        pos.z < PLATFORM_EDGE_Z - 0.25f -> when {
            pos.x < CAR4_END_X -> "专列 · 4号蒸汽机车"
            pos.x < CAR3_END_X -> "专列 · 3号邮车铁室"
            pos.x < CAR2_END_X -> "专列 · 2号维多利亚餐车"
            else -> "专列 · 1号头等沙龙"
        }
        pos.z > 10.5f -> "南侧 · 雾钟广场与南大门"
        pos.x < -36.0f -> "远西 · 维多利亚炼煤工坊"
        pos.x < -13.5f -> "西侧 · 蒸汽货运废墟"
        pos.x > 36.0f -> "远东 · 月光哥特墓园"
        pos.x > 13.5f -> "东侧 · 哥特钟楼花园"
        pos.z > ARCHWAY_Z -> "中央 · 哥特候车大厅"
        else -> "中央 · 1号午夜雨棚站台"
    }
}

data class EscapeeRoleSpec(
    val id: Int,
    val assetKey: String,
    val displayName: String,
    val roleTag: String,
    val speed: Float,
    val valveRateBoost: Float,
    val canRescue: Boolean,
    val prefersStealthAndTrolley: Boolean,
    val markerHeight: Float,
)

object EscapeeRoster {
    val ALL = listOf(
        EscapeeRoleSpec(0, "newsboy", "报童", "牵制板区", 2.22f, 0.90f, false, false, 1.66f),
        EscapeeRoleSpec(1, "schoolmistress", "女教师", "破译救援", 2.05f, 1.15f, true, true, 1.92f),
        EscapeeRoleSpec(2, "boxer", "拳师", "修机技师", 1.98f, 1.35f, true, false, 2.04f),
    )
}
