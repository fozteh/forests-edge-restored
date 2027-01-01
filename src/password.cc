#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <string>
#include "password.h"


#define PREFIX       "$pbkdf2-sha256$"
#define ROUNDS       100000
#define MAX_ROUNDS   10000000
#define SALT_BYTES   16
#define HASH_BYTES   32


/*
 *   SHA-256 (FIPS 180-4)
 */


struct sha256 {
  uint32_t         h  [ 8 ];
  unsigned char  buf  [ 64 ];
  uint64_t    length;
};


static const uint32_t K [ 64 ] = {
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,
  0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,
  0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,
  0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,
  0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,
  0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,
  0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,
  0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,
  0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2 };


static inline uint32_t rotr( uint32_t x, int n )
{
  return ( x >> n ) | ( x << ( 32-n ) );
}


static void compress( uint32_t* h, const unsigned char* p )
{
  uint32_t  w  [ 64 ];
  uint32_t  s  [ 8 ];

  for( int i = 0; i < 16; i++ )
    w[i] = (uint32_t) p[4*i] << 24 | (uint32_t) p[4*i+1] << 16
      | (uint32_t) p[4*i+2] << 8 | p[4*i+3];
  for( int i = 16; i < 64; i++ )
    w[i] = w[i-16]+w[i-7]
      +( rotr( w[i-15], 7 )^rotr( w[i-15], 18 )^( w[i-15] >> 3 ) )
      +( rotr( w[i-2], 17 )^rotr( w[i-2], 19 )^( w[i-2] >> 10 ) );

  memcpy( s, h, sizeof( s ) );

  for( int i = 0; i < 64; i++ ) {
    uint32_t t1 = s[7]+( rotr( s[4], 6 )^rotr( s[4], 11 )^rotr( s[4], 25 ) )
      +( ( s[4] & s[5] )^( ~s[4] & s[6] ) )+K[i]+w[i];
    uint32_t t2 = ( rotr( s[0], 2 )^rotr( s[0], 13 )^rotr( s[0], 22 ) )
      +( ( s[0] & s[1] )^( s[0] & s[2] )^( s[1] & s[2] ) );
    for( int j = 7; j > 0; j-- )
      s[j] = s[j-1];
    s[4] += t1;
    s[0]  = t1+t2;
    }

  for( int i = 0; i < 8; i++ )
    h[i] += s[i];
}


static void start( sha256& c )
{
  static const uint32_t first [ 8 ] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372,
    0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };

  memcpy( c.h, first, sizeof( first ) );
  c.length = 0;
}


static void add( sha256& c, const void* data, size_t n )
{
  const unsigned char* p = (const unsigned char*) data;

  for( ; n > 0; n-- ) {
    c.buf[ c.length++%64 ] = *p++;
    if( c.length%64 == 0 )
      compress( c.h, c.buf );
    }
}


static void finish( sha256& c, unsigned char* out )
{
  uint64_t       bits  = c.length*8;
  unsigned char  size  [ 8 ];

  add( c, "\x80", 1 );
  while( c.length%64 != 56 )
    add( c, "\0", 1 );
  for( int i = 0; i < 8; i++ )
    size[i] = bits >> ( 56-8*i );
  add( c, size, 8 );

  for( int i = 0; i < HASH_BYTES; i++ )
    out[i] = c.h[i/4] >> ( 24-8*( i%4 ) );
}


/*
 *   PBKDF2-HMAC-SHA256 (RFC 8018), one block
 */


static void pbkdf2( const char* password, const unsigned char* salt,
  size_t salt_size, int rounds, unsigned char* out )
{
  unsigned char  key  [ 64 ] = { 0 };
  unsigned char  pad  [ 64 ];
  unsigned char    u  [ HASH_BYTES ];
  sha256       inner, outer, c;

  if( strlen( password ) > 64 ) {
    start( c );
    add( c, password, strlen( password ) );
    finish( c, key );
    }
  else
    memcpy( key, password, strlen( password ) );

  for( int i = 0; i < 64; i++ )
    pad[i] = key[i]^0x36;
  start( inner );
  add( inner, pad, 64 );

  for( int i = 0; i < 64; i++ )
    pad[i] = key[i]^0x5c;
  start( outer );
  add( outer, pad, 64 );

  memset( out, 0, HASH_BYTES );

  for( int r = 0; r < rounds; r++ ) {
    c = inner;
    if( r == 0 ) {
      add( c, salt, salt_size );
      add( c, "\0\0\0\1", 4 );
      }
    else
      add( c, u, HASH_BYTES );
    finish( c, u );
    c = outer;
    add( c, u, HASH_BYTES );
    finish( c, u );
    for( int i = 0; i < HASH_BYTES; i++ )
      out[i] ^= u[i];
    }
}


/*
 *   STORED FORM
 */


static std::string to_hex( const unsigned char* data, int size )
{
  static const char  digit  [] = "0123456789abcdef";
  std::string          hex;

  for( int i = 0; i < size; i++ ) {
    hex += digit[ data[i] >> 4 ];
    hex += digit[ data[i] & 15 ];
    }

  return hex;
}


static bool from_hex( const char* hex, unsigned char* data, int size )
{
  unsigned int value;

  for( int i = 0; i < size; i++ ) {
    if( strspn( hex+2*i, "0123456789abcdef" ) < 2
      || sscanf( hex+2*i, "%2x", &value ) != 1 )
      return false;
    data[i] = value;
    }

  return true;
}


bool is_hashed( const char* stored )
{
  return !strncmp( stored, PREFIX, strlen( PREFIX ) );
}


const char* hash_password( const char* password )
{
  static std::string  stored;
  unsigned char         salt  [ SALT_BYTES ];
  unsigned char         hash  [ HASH_BYTES ];
  char                rounds  [ 20 ];
  FILE*                   fp;

  if( ( fp = fopen( "/dev/urandom", "rb" ) ) == NULL
    || fread( salt, 1, SALT_BYTES, fp ) != SALT_BYTES ) {
    fprintf( stderr, "No source of random numbers for passwords.\n" );
    exit( 1 );
    }
  fclose( fp );

  pbkdf2( password, salt, SALT_BYTES, ROUNDS, hash );

  snprintf( rounds, sizeof( rounds ), "%d$", ROUNDS );
  stored = PREFIX;
  stored += rounds+to_hex( salt, SALT_BYTES )+"$"+to_hex( hash, HASH_BYTES );

  return stored.c_str( );
}


bool check_password( const char* password, const char* stored )
{
  unsigned char  salt  [ SALT_BYTES ];
  unsigned char  hash  [ HASH_BYTES ];
  unsigned char  want  [ HASH_BYTES ];
  int          rounds;
  int            used  = 0;
  int            diff  = 0;

  if( *stored == '\0' )
    return false;

  if( !is_hashed( stored ) )
    return !strcmp( password, stored );

  stored += strlen( PREFIX );

  if( sscanf( stored, "%d$%n", &rounds, &used ) != 1 || used == 0
    || rounds < 1 || rounds > MAX_ROUNDS
    || strlen( stored+used ) != 2*SALT_BYTES+1+2*HASH_BYTES
    || !from_hex( stored+used, salt, SALT_BYTES )
    || !from_hex( stored+used+2*SALT_BYTES+1, want, HASH_BYTES ) )
    return false;

  pbkdf2( password, salt, SALT_BYTES, rounds, hash );

  for( int i = 0; i < HASH_BYTES; i++ )
    diff |= hash[i]^want[i];

  return diff == 0;
}


/*
 *   CHARACTER FILES
 *
 *   The password is the field "Pswd", a length byte and the text, and is
 *   always followed by the field "Sett".
 */


bool rewrite_password( const char* path, const char* password )
{
  std::string    data, old, next, temp;
  char            buf  [ 4096 ];
  struct stat    info;
  size_t          pos, n;
  FILE*            fp;

  if( stat( path, &info ) != 0 || !S_ISREG( info.st_mode )
    || ( fp = fopen( path, "rb" ) ) == NULL )
    return false;
  while( ( n = fread( buf, 1, sizeof( buf ), fp ) ) > 0 )
    data.append( buf, n );
  fclose( fp );

  for( pos = 0; ; pos++ ) {
    if( ( pos = data.find( "Pswd", pos ) ) == std::string::npos
      || pos+5 > data.size( ) )
      return false;
    n = (unsigned char) data[pos+4];
    if( data.compare( pos+5+n < data.size( ) ? pos+5+n : data.size( ),
      4, "Sett" ) == 0 )
      break;
    }

  old = data.substr( pos+5, n );

  if( password == NULL ) {
    if( old.empty( ) || is_hashed( old.c_str( ) ) )
      return false;
    password = old.c_str( );
    }

  next = hash_password( password );
  data.replace( pos+4, n+1, std::string( 1, (char) next.size( ) )+next );

  /* a name starting with a dot is never taken for a character */
  temp = path;
  temp.insert( temp.rfind( '/' )+1, "." );

  if( ( fp = fopen( temp.c_str( ), "wb" ) ) == NULL )
    return false;
  fchmod( fileno( fp ), info.st_mode & 0777 );
  n = fwrite( data.data( ), 1, data.size( ), fp );
  if( fclose( fp ) != 0 || n != data.size( )
    || rename( temp.c_str( ), path ) != 0 ) {
    unlink( temp.c_str( ) );
    return false;
    }

  return true;
}
