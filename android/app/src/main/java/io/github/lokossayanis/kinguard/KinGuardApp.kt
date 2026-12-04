package io.github.lokossayanis.kinguard

import android.app.Application

class KinGuardApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
