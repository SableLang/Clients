# Clients

Clients for databases, caches, message brokers and Kubernetes, a query layer
and real-time hubs, written in [Sable](https://github.com/Rikarin/Sable) on
its standard library.

It is a Sable workspace of one package per client, each with its own version,
so that a program builds only the clients it uses and a fix to one releases
only that one. No client wraps a C library but SQLite's, as SQLite is one.

## Status

What the clients share is written: the wire layer, SASL and the test support.
PostgreSQL's driver runs statements and transactions, with exact values, and so
does SQLite's. The query layer reads and writes entities on both. Every other client is still
planned: its package is empty. None is published (`publish: false` in each
`package.sb`).
[#1](https://github.com/SableLang/Clients/issues/1) tracks the work client by
client, in the order it has to happen.

## The clients

| Package | Module | What it is | State | Issues |
|---|---|---|---|---|
| `sable-postgres` | `Postgres` | PostgreSQL, the reference driver for `Sable.Data` | the driver works: exact values, prepared statements, batches in one round trip | [#10](https://github.com/SableLang/Clients/issues/10)–[#17](https://github.com/SableLang/Clients/issues/17) |
| `sable-sqlite` | `Sqlite` | SQLite, for `Sable.Data` | the driver works: files and memory, transactions, cancelling | [#18](https://github.com/SableLang/Clients/issues/18)–[#21](https://github.com/SableLang/Clients/issues/21) |
| `sable-mysql` | `MySql` | MySQL and MariaDB, for `Sable.Data` | planned | [#22](https://github.com/SableLang/Clients/issues/22)–[#24](https://github.com/SableLang/Clients/issues/24) |
| `sable-sqlserver` | `SqlServer` | SQL Server, for `Sable.Data` | planned | [#25](https://github.com/SableLang/Clients/issues/25)–[#28](https://github.com/SableLang/Clients/issues/28) |
| `sable-redis` | `Redis` | Redis and Valkey | one connection shared by a whole program, made again when it is lost, over RESP3 or RESP2, with TLS. The commands of Redis 8.0 are methods, one at a time, in batches or in transactions, which can depend on what was read before; scripts are run by their hash, channels are subscribed to on the same connection, and told of what was missed, large values are gone through a part at a time, and any other command can be sent. All of it on a cluster too, whose slots are followed as they move, and whose replicas can be read from | [#39](https://github.com/SableLang/Clients/issues/39)–[#45](https://github.com/SableLang/Clients/issues/45), [#47](https://github.com/SableLang/Clients/issues/47) |
| `sable-mqtt` | `Mqtt`, `Mqtt.Server` | MQTT 3.1.1 and 5.0 | one client shared by a whole program, over TCP, TLS or WebSocket: all three levels, subscriptions as sequences that slow the server down where the program is slow, requests and their answers. A lost connection is made again and the session goes on, a message of level 2 arriving once, also across programs with a store. A server to run inside a program, over the same transports: shared subscriptions, kept messages, wills and sessions, in memory; hooks that say who may do what, and limits for each client | [#48](https://github.com/SableLang/Clients/issues/48)–[#52](https://github.com/SableLang/Clients/issues/52), [#102](https://github.com/SableLang/Clients/issues/102) |
| `sable-amqp` | `Amqp` | AMQP 0-9-1, for RabbitMQ | planned | [#48](https://github.com/SableLang/Clients/issues/48), [#53](https://github.com/SableLang/Clients/issues/53)–[#56](https://github.com/SableLang/Clients/issues/56) |
| `sable-kafka` | `Kafka` | Kafka | planned | [#48](https://github.com/SableLang/Clients/issues/48), [#57](https://github.com/SableLang/Clients/issues/57)–[#62](https://github.com/SableLang/Clients/issues/62) |
| `sable-kubernetes` | `Kubernetes` | the Kubernetes API | planned | [#73](https://github.com/SableLang/Clients/issues/73)–[#87](https://github.com/SableLang/Clients/issues/87) |

And what they share, which is not for programs:

| Package | Module | What it is | State | Issues |
|---|---|---|---|---|
| `sable-wire` | `Wire` | framed reading, TCP and Unix sockets, and changing to TLS midway | written | [#6](https://github.com/SableLang/Clients/issues/6) |
| | `Wire.Sasl` | PLAIN, SCRAM and OAUTHBEARER | written | [#7](https://github.com/SableLang/Clients/issues/7) |
| `sable-db` | `Db` | a query layer on `Sable.Data`, for any driver | joined rows as several values, one-to-many joins, lists as parameters, entities, [typed queries and writes](docs/query-layer.md) on PostgreSQL and SQLite, relationships loaded with the rows, a unit of work, reading a database's schema, and migrations | [#29](https://github.com/SableLang/Clients/issues/29)–[#38](https://github.com/SableLang/Clients/issues/38) |
| `sable-db-tool` | `DbTool` | the command `sable db`, for `sable-db` | [migrations](docs/query-layer.md#migrations): add, list, migrate, undo, script and mark, on PostgreSQL and SQLite | [#37](https://github.com/SableLang/Clients/issues/37) |
| `sable-client-testing` | `ClientTesting` | for the clients' tests, never published: servers in containers, a scripted peer, certificates | written | [#5](https://github.com/SableLang/Clients/issues/5) |

These are decided to be packages of their own too, and are added by the
issues that choose the rest of their names:

| Package | What it is | Issues |
|---|---|---|
| not named yet | a `DistributedCache` for `Sable.Caching` on `sable-redis`, which then does not need `Sable.Caching` | [#46](https://github.com/SableLang/Clients/issues/46) |
| not named yet | hubs compatible with SignalR: the server and the client apart, over a shared protocol | [#63](https://github.com/SableLang/Clients/issues/63)–[#72](https://github.com/SableLang/Clients/issues/72) |

Packages are called `sable-<client>`. Modules do not use the `Sable.` prefix,
which is kept for the standard library, so an import shows whether something
ships with Sable or comes from a package. The split and the names were decided
in [#2](https://github.com/SableLang/Clients/issues/2).

## PostgreSQL behind PgBouncer

`sable-postgres` prepares the statements a connection repeats. Behind
PgBouncer with `pool_mode = transaction` that needs its
`max_prepared_statements` above 0, as it is by default in 1.25. Where it is 0,
or PgBouncer is older than 1.21, which has no such setting:

- Put `Max Auto Prepare=0` in the connection string. Statements then run
  without a name; one that gives rows takes two round trips, a batch still one.
- Do not call `Connection.prepare`, which prepares a statement in any case.

In that mode also put `No Reset On Close=true` where a `DataSource` is used: it
resets a session before it lends a connection again, and PgBouncer would give
that to any session it has free.

Tested with PgBouncer 1.25, with the setting at 100 and at 0.

## How SQLite is linked

`sable-sqlite` has SQLite's source in it (3.55.0, with FTS5, R*Tree and JSON)
and compiles it, which needs `clang` on the machine that builds, and `ar`, or
`llvm-ar` on Windows. With the feature `system` it links the machine's own
instead: `libsqlite3`, or `winsqlite3` on Windows, from 3.37 on.

The bundled copy is tested on Linux, macOS and Windows; `system` was tested on
macOS alone. Building for another system than the one that builds, a phone's
say, is not provided for yet
([#18](https://github.com/SableLang/Clients/issues/18)).

## Building

The toolchain version is pinned in `sable-toolchain`. From the root, each
command covers every package; `-p sable-redis` names one.

```bash
sable build
```

```bash
sable check --deny-warnings
```

```bash
sable test
```

```bash
sable test --doc
```

```bash
sable fmt --check
```

[CONTRIBUTING.md](CONTRIBUTING.md) has the layout and how to add a client.

## License

[Apache-2.0](LICENSE). Code ported from an existing client keeps that
project's copyright notice, as [CONTRIBUTING.md](CONTRIBUTING.md#ported-code)
says.
