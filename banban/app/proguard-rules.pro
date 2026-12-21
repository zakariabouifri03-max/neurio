# Room
-keep class * extends androidx.room.RoomDatabase { <init>(...); }
-keep @androidx.room.Entity class * { *; }
-dontwarn androidx.room.paging.**
-keep class com.banban.aireply.data.db.** { *; }

# Coroutines
-dontwarn kotlinx.coroutines.**

# DataStore
-dontwarn androidx.datastore.**

# WorkManager
-keep class * extends androidx.work.ListenableWorker { <init>(...); }

# androidx.security-crypto (EncryptedSharedPreferences) + Tink
-keep class androidx.security.crypto.** { *; }
-keep class com.google.crypto.tink.** { *; }
-dontwarn com.google.crypto.tink.**
-dontwarn com.google.errorprone.annotations.**
-dontwarn org.conscrypt.**
-keepattributes Signature, InnerClasses, EnclosingMethod
