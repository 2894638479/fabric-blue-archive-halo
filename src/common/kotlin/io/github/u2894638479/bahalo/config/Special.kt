package io.github.u2894638479.bahalo.config

import kotlinx.serialization.Serializable

@Serializable
class Special {
    var transparency = true
    var depthWrite = true
    var clientCache = true
    var combineBeacon = false
    var combineRadius = 1.0
    var bonus = false
    var extraFarPlane = 0.0
    var lodPrecision = 100.0
    var columnSides = 3
    var enablePlayerHalos = true
    var enableBeaconHalos = true

}
