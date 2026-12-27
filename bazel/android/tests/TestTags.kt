package fixture.tags

import kotlin.experimental.ExperimentalObjCRefinement
import kotlin.native.HiddenFromObjC

@OptIn(ExperimentalObjCRefinement::class)
@HiddenFromObjC
public object TestTags {
    public val DISCOVER: String = screenName()
}

internal expect fun screenName(): String
