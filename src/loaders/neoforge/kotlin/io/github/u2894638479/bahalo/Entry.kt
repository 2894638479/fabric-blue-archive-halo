package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraft.util.Identifier
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent
import net.neoforged.neoforge.client.event.EntityRenderersEvent
import net.neoforged.neoforge.client.event.RenderLevelStageEvent
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent
import net.neoforged.fml.ModList
import net.neoforged.fml.common.Mod
import net.neoforged.fml.loading.FMLEnvironment
import net.neoforged.fml.loading.FMLPaths
import net.neoforged.api.distmarker.Dist
import net.neoforged.neoforge.client.event.ClientTickEvent
import net.neoforged.neoforge.client.gui.IConfigScreenFactory
import net.neoforged.neoforge.common.NeoForge.EVENT_BUS
import org.slf4j.LoggerFactory
import thedarkcolour.kotlinforforge.neoforge.forge.MOD_BUS

internal val haloConfigDir get() = FMLPaths.CONFIGDIR.get()

@Mod("blue_archive_halo")
object Entry {
    const val id = "blue-archive-halo"
    val logger = LoggerFactory.getLogger(id)
    val texture = requireNotNull(Identifier.of(id, "textures/pure_white.png"))

    init {
        if (FMLEnvironment.dist == Dist.CLIENT) Client.register()
    }
}

private object Client {
    fun register() {
        MOD_BUS.addListener { event: EntityRenderersEvent.RegisterRenderers ->
            event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
        }
        EVENT_BUS.addListener { event: EntityJoinLevelEvent -> encounter(event.entity) }
        EVENT_BUS.addListener { _: ClientPlayerNetworkEvent.LoggingOut -> Config.instance.roster.disconnect() }
        EVENT_BUS.addListener { event: RenderLevelStageEvent ->
            if (event.stage == RenderLevelStageEvent.Stage.AFTER_ENTITIES) {
                renderCachedBeacons(event.poseStack, event.camera, event.partialTick.getTickDelta(false))
            }
        }
        // KotlinMCUI may install its host after mod construction. Headless has no screen.
        var registered = false
        EVENT_BUS.addListener { event: ClientTickEvent.Post ->
            endClientTick()
            if (!registered && GuiEntry.canCreateScreen) {
                val container = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
                container.registerExtensionPoint(IConfigScreenFactory::class.java) {
                    IConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
                }
                registered = true
            }
        }
    }
}
