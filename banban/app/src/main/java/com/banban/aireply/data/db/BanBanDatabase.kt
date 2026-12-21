package com.banban.aireply.data.db

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [ReplyRecordEntity::class, KeywordRuleEntity::class],
    version = 1,
    exportSchema = false
)
abstract class BanBanDatabase : RoomDatabase() {
    abstract fun replyDao(): ReplyDao
    abstract fun keywordRuleDao(): KeywordRuleDao

    companion object {
        @Volatile
        private var instance: BanBanDatabase? = null

        fun getInstance(context: Context): BanBanDatabase =
            instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext,
                    BanBanDatabase::class.java,
                    "banban.db"
                )
                    .fallbackToDestructiveMigration()
                    .build()
                    .also { instance = it }
            }
    }
}
