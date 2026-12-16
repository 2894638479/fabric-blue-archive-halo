package io.github.u2894638479.bahalo.config

import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

/** Session-facing player lists; only explicitly changed lists are persisted in [saved]. */
internal class PlayerRoster(private val saved: PlayerRings) {
    private val encountered = linkedSetOf<String>()
    private val temporary = linkedMapOf<String, MutableList<RingInfo>>()
    private val original = linkedMapOf<String, String>()
    private var namesCache: MutableSet<String>? = null

    fun encounter(name: String) {
        if (encountered.add(name)) namesCache = null
    }

    fun rings(name: String): MutableList<RingInfo> {
        encounter(name)
        return saved.map[name] ?: temporary.getOrPut(name) { saved.defaultRings(false) }
    }

    fun names(self: String): MutableSet<String> {
        namesCache?.takeIf { it.firstOrNull() == self }?.let { return it }
        return linkedSetOf<String>().apply {
            add(self)
            addAll(encountered)
            addAll(saved.map.keys)
        }.also { namesCache = it }
    }

    fun edit(name: String): MutableList<RingInfo> {
        saved.map[name]?.let { return it }
        val list = rings(name)
        // Capture nested styles and sub-rings once, not on every frame.
        original.getOrPut(name) { Json.encodeToString(list) }
        return list
    }

    fun current(name: String): MutableList<RingInfo>? = saved.map[name] ?: temporary[name]

    /** Promote a list after an import has been confirmed, including imports matching defaults. */
    fun keep(name: String) {
        val list = current(name) ?: return
        saved.map[name] = list
        temporary.remove(name)
        original.remove(name)
        namesCache = null
    }

    /** Persist only temporary lists actually changed through an expanded editor. */
    fun flush() {
        // keep() removes the snapshot. Never scan or serialize unedited passers-by.
        for ((name, before) in original.toMap()) {
            val list = temporary[name] ?: continue
            if (Json.encodeToString(list) != before) keep(name)
        }
    }

    fun exceedsLimit(limit: Int) = saved.values.any { it.size > limit } ||
        original.keys.any { (temporary[it]?.size ?: 0) > limit }

    fun staysListed(name: String, self: String) = name == self || name in encountered

    fun remove(name: String) {
        saved.map.remove(name)
        temporary.remove(name)
        original.remove(name)
        // Keep the name if it is this session's self or has been encountered.
        namesCache = null
    }

    fun disconnect() {
        flush()
        temporary.clear()
        original.clear()
        encountered.clear()
        namesCache = null
    }
}
