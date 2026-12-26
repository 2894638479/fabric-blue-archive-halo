package io.github.u2894638479.bahalo

import io.github.u2894638479.bahalo.config.Config
import io.github.u2894638479.bahalo.render.BeaconHaloRenderer
import net.minecraft.block.entity.BlockEntityType
import net.minecraft.client.util.math.MatrixStack
import org.joml.Matrix4f
import net.minecraftforge.client.event.ClientPlayerNetworkEvent
import net.minecraftforge.client.event.EntityRenderersEvent
import net.minecraftforge.client.event.RenderLevelStageEvent
import net.minecraftforge.event.entity.EntityJoinLevelEvent
import net.minecraftforge.fml.ModList
import net.minecraftforge.fml.common.Mod
import net.minecraftforge.fml.loading.FMLEnvironment
import net.minecraftforge.fml.loading.FMLPaths
import net.minecraftforge.api.distmarker.Dist
import net.minecraftforge.client.ConfigScreenHandler.ConfigScreenFactory
import net.minecraftforge.common.MinecraftForge.EVENT_BUS
import net.minecraftforge.event.TickEvent
import net.minecraftforge.eventbus.api.IEventBus
import net.minecraftforge.fml.javafmlmod.FMLJavaModLoadingContext

internal val haloConfigDir get() = FMLPaths.CONFIGDIR.get()

@Mod("blue_archive_halo")
class HaloMod(context: FMLJavaModLoadingContext) {
    init {
        if (FMLEnvironment.dist == Dist.CLIENT) Client.register(context.modEventBus)
    }
}

// Older Forge supplies the active stack. 50/52 dispatch AFTER_ENTITIES with
// the view rotation in both matrix slots. Vanilla draws block entities
// with a fresh stack there; applying that rotation again would displace rings.
private fun beaconStack(stack: MatrixStack?) = stack
private fun beaconStack(@Suppress("UNUSED_PARAMETER") view: Matrix4f) = MatrixStack()

private object Client {
    fun register(modBus: IEventBus) {
        modBus.addListener { event: EntityRenderersEvent.RegisterRenderers ->
            event.registerBlockEntityRenderer(BlockEntityType.BEACON, ::BeaconHaloRenderer)
        }
        EVENT_BUS.addListener { event: EntityJoinLevelEvent -> encounter(event.entity) }
        EVENT_BUS.addListener { _: ClientPlayerNetworkEvent.LoggingOut -> Config.instance.roster.disconnect() }
        EVENT_BUS.addListener { event: RenderLevelStageEvent ->
            if (event.stage == RenderLevelStageEvent.Stage.AFTER_ENTITIES) {
                renderCachedBeacons(beaconStack(event.poseStack), event.camera, event.partialTick)
            }
        }
        // KotlinMCUI may install its host after mod construction. Headless has no screen.
        var registered = false
        EVENT_BUS.addListener { event: TickEvent.ClientTickEvent ->
            if (event.phase != TickEvent.Phase.END) return@addListener
            endClientTick()
            if (!registered && GuiEntry.canCreateScreen) {
                val container = ModList.get().getModContainerById("blue_archive_halo").orElseThrow()
                container.registerExtensionPoint(ConfigScreenFactory::class.java) {
                    ConfigScreenFactory { _, parent -> GuiEntry.createScreen() ?: parent }
                }
                registered = true
            }
        }
    }
}
