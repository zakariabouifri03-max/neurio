package com.banban.aireply

import android.app.Application
import com.banban.aireply.data.db.BanBanDatabase
import com.banban.aireply.data.repository.ReplyRepository
import com.banban.aireply.data.settings.SettingsRepository
import com.banban.aireply.security.AccountRepository
import com.banban.aireply.worker.CleanupWorker

class BanBanApplication : Application() {

    lateinit var repository: ReplyRepository
        private set
    lateinit var settingsRepository: SettingsRepository
        private set
    lateinit var accountRepository: AccountRepository
        private set

    override fun onCreate() {
        super.onCreate()
        instance = this
        val database = BanBanDatabase.getInstance(this)
        settingsRepository = SettingsRepository(this)
        accountRepository = AccountRepository(this)
        repository = ReplyRepository(
            replyDao = database.replyDao(),
            keywordRuleDao = database.keywordRuleDao(),
            settingsRepository = settingsRepository
        )
        CleanupWorker.schedule(this)
    }

    companion object {
        @Volatile
        var instance: BanBanApplication? = null
            private set
    }
}
