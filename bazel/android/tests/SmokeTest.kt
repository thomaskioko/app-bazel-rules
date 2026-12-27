package fixture.benchmark

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import fixture.tags.TestTags

public class SmokeTest : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }

    override fun onStart() {
        val screen = Bundle()
        screen.putString("screen", TestTags.DISCOVER)
        finish(Activity.RESULT_OK, screen)
    }
}
