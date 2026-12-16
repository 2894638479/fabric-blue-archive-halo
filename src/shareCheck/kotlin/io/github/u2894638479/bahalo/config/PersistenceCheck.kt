package io.github.u2894638479.bahalo.config

import io.github.u2894638479.bahalo.cache.BeaconCache
import io.github.u2894638479.bahalo.cache.BeaconCacheMap
import io.github.u2894638479.bahalo.math.HaloColor
import io.github.u2894638479.bahalo.math.Vec3L
import kotlinx.serialization.json.Json
import java.nio.file.Files

internal fun checkPersistence() {
    val dir = Files.createTempDirectory("bahalo-check-").toFile()
    try {
        val file = dir.resolve("rings.json")
        val errors = mutableListOf<Exception>()
        val storage = JsonFile(file, Json, RingInfo.serializer()) { _, e -> errors.add(e) }
        storage.readOrElse { RingInfo() }
        check(errors.isEmpty() && !file.exists())
        val corrupt = "{\"radius\":"
        file.writeText(corrupt)
        val recovered = storage.readOrElse { RingInfo().apply { radius = 0.42 } }
        check(errors.size == 1 && file.readText() == corrupt)
        check(storage.save(recovered))
        check(storage.readOrElse { error("saved file unreadable") }.radius == 0.42)
        val original = file.readBytes()
        recovered.radius = Double.NaN
        check(!storage.save(recovered) && errors.size == 2)
        check(original.contentEquals(file.readBytes()))
        recovered.radius = 0.8
        check(storage.save(recovered))
        check(dir.listFiles()!!.single { it.extension == "bak" }.readText() == corrupt)
        check(dir.listFiles()!!.none { it.extension == "tmp" })
    } finally {
        dir.listFiles()?.forEach { it.delete() }
        dir.delete()
    }
}

internal fun checkBeaconCache() {
    val cache = BeaconCacheMap()
    val beam = BeaconCache(listOf(ColorSampler.Segment(2, HaloColor.WHITE)), 2)
    val pos = Vec3L(-1, 60, 32)
    cache[pos] = beam
    // Off-diagonal chunk (-2, 2) is missing. Do not inspect the live block yet.
    check(!cache.removeInactive({ x, z -> x != -2 || z != 2 }) { error("partial neighborhood") })
    val visited = mutableSetOf<Pair<Int, Int>>()
    check(!cache.removeInactive({ x, z -> visited.add(x to z) }) { it == pos })
    check(visited == (-2..0).flatMap { x -> (1..3).map { z -> x to z } }.toSet())
    check(cache.removeInactive({ _, _ -> true }) { false } && cache.isEmpty())

    cache[Vec3L(0, 60, 0)] = beam
    cache[Vec3L(2, 60, 0)] = beam
    cache[Vec3L(0, 61, 0)] = beam
    cache[Vec3L(0, 60, 1)] = BeaconCache(listOf(ColorSampler.Segment(3, HaloColor.WHITE)), 1)
    cache[Vec3L(1, 60, 0)] = beam // bridges the first two groups, not the others
    val groups = cache.groups(1.0)
    check(groups.map { it.size }.sorted() == listOf(1, 1, 3))
    check(groups.single { it.size == 3 }.all { it.key.y == 60L && it.value == beam })
}
