package com.stationescape.gothic.game

import android.util.Log
import com.pico.spatial.core.ecs.Entity
import com.pico.spatial.core.ecs.ModelComponent
import kotlinx.coroutines.CancellationException

private const val ASSET_TAG = "GothicStation"

/** Loads all Blender-exported GLB assets for the 19th-century Gothic Station & 4 Walk-Through Carriages. */
internal class AssetLoader {
    private val loaded = mutableMapOf<String, Entity>()

    private val manifest = listOf(
        "sky_dome" to "asset://station/sky_dome.glb",
        "hall" to "asset://station/hall.glb",
        "hall_glass" to "asset://station/hall_glass.glb",
        "platform" to "asset://station/platform.glb",
        "carriages" to "asset://station/carriages.glb",
        "expansion" to "asset://station/expansion.glb",
        "steam" to "asset://station/steam.glb",
        "cipher_machine" to "asset://props/cipher_machine.glb",
        "rocket_chair" to "asset://props/rocket_chair.glb",
        "pallet_board" to "asset://props/pallet_board.glb",
        "vault_window" to "asset://props/vault_window.glb",
        "blood_splatter" to "asset://props/blood_splatter.glb",
        "slash_crescent" to "asset://props/slash_crescent.glb",
        "brass_key" to "asset://props/brass_key.glb",
        "dining_trolley" to "asset://props/dining_trolley.glb",
        "steam_valve" to "asset://props/steam_valve.glb",
        "punch" to "asset://props/stationmaster_punch.glb",
        "lantern" to "asset://props/stationmaster_lantern.glb",
        "newsboy" to "asset://characters/newsboy.glb",
        "schoolmistress" to "asset://characters/schoolmistress.glb",
        "boxer" to "asset://characters/boxer.glb",
    )

    suspend fun loadAll() {
        for ((key, uri) in manifest) {
            try {
                val entity = Entity.loadSuspend(uri)
                if (entity.getChildrenCount() > 0 || entity.components.has<ModelComponent>()) {
                    loaded[key] = entity
                    Log.i(ASSET_TAG, "Loaded Blender GLB: $uri")
                } else {
                    entity.destroy(true)
                    Log.w(ASSET_TAG, "Empty GLB: $uri")
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (err: Exception) {
                Log.e(ASSET_TAG, "Failed loading $uri", err)
            }
        }
        val missing = manifest.map { it.first }.filterNot(loaded::containsKey)
        check(missing.isEmpty()) { "Missing required Blender assets: ${missing.joinToString()}" }
    }

    fun take(key: String): Entity = requireNotNull(loaded.remove(key)) { "Asset '$key' already taken or missing" }

    fun clone(key: String): Entity {
        val template = requireNotNull(loaded[key]) { "Asset template '$key' missing" }
        return requireNotNull(
            template.clone(Entity.CloneOptions(recursive = true, shouldShareMaterialInstance = true))
        )
    }

    fun disposeTemplates() {
        loaded.values.forEach { it.destroy(true) }
        loaded.clear()
    }
}
