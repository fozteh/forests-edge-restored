#include <stddef.h>

/*
 *   PASSWORDS
 *
 *   Passwords are kept as salted PBKDF2-HMAC-SHA256 hashes, which cannot be
 *   turned back into the password:
 *
 *      $pbkdf2-sha256$<rounds>$<salt in hex>$<hash in hex>
 *
 *   Files from before this hold the password itself.  They are converted when
 *   the game starts.
 */

bool          is_hashed            ( const char* stored );
const char*   hash_password        ( const char* password );
bool          check_password       ( const char* password, const char* stored );

/* Replace the password in a character file.  With no new password an
   unhashed one is hashed and anything else is left alone.  False if nothing
   was changed. */
bool          rewrite_password     ( const char* path, const char* password = NULL );
