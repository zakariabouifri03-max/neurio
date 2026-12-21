package com.banban.aireply.data.db

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface ReplyDao {

    @Query("SELECT * FROM replies ORDER BY createdAt DESC LIMIT :limit")
    fun observeRecent(limit: Int = 500): Flow<List<ReplyRecordEntity>>

    @Query("SELECT * FROM replies WHERE status = :status ORDER BY createdAt DESC LIMIT :limit")
    fun observeByStatus(status: String, limit: Int = 200): Flow<List<ReplyRecordEntity>>

    @Query("SELECT * FROM replies WHERE platform = :platform ORDER BY createdAt DESC LIMIT :limit")
    fun observeByPlatform(platform: String, limit: Int = 200): Flow<List<ReplyRecordEntity>>

    @Query("SELECT * FROM replies WHERE id = :id LIMIT 1")
    suspend fun getById(id: Long): ReplyRecordEntity?

    @Insert
    suspend fun insert(record: ReplyRecordEntity): Long

    @Update
    suspend fun update(record: ReplyRecordEntity)

    @Delete
    suspend fun delete(record: ReplyRecordEntity)

    @Query("DELETE FROM replies WHERE id = :id")
    suspend fun deleteById(id: Long)

    @Query("DELETE FROM replies")
    suspend fun deleteAll()

    @Query(
        "SELECT replyText FROM replies WHERE platform = :platform AND status = 'sent' " +
            "AND replyText != '' ORDER BY createdAt DESC LIMIT :limit"
    )
    suspend fun recentSentReplies(platform: String, limit: Int = 10): List<String>

    @Query(
        "SELECT * FROM replies WHERE commentFingerprint = :fingerprint " +
            "AND platform = :platform AND createdAt >= :since ORDER BY createdAt DESC LIMIT 5"
    )
    suspend fun recentDuplicates(
        fingerprint: String,
        platform: String,
        since: Long
    ): List<ReplyRecordEntity>

    @Query("SELECT COUNT(*) FROM replies WHERE createdAt >= :since")
    suspend fun countSince(since: Long): Int

    @Query("DELETE FROM replies WHERE createdAt < :olderThan")
    suspend fun deleteOlderThan(olderThan: Long): Int
}

@Dao
interface KeywordRuleDao {

    @Query("SELECT * FROM keyword_rules ORDER BY createdAt DESC")
    fun observeAll(): Flow<List<KeywordRuleEntity>>

    @Query("SELECT * FROM keyword_rules WHERE enabled = 1")
    suspend fun getEnabled(): List<KeywordRuleEntity>

    @Insert
    suspend fun insert(rule: KeywordRuleEntity): Long

    @Update
    suspend fun update(rule: KeywordRuleEntity)

    @Query("DELETE FROM keyword_rules WHERE id = :id")
    suspend fun deleteById(id: Long)

    @Query("DELETE FROM keyword_rules")
    suspend fun deleteAll()
}
