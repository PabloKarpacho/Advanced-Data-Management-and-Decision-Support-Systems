Advanced Data Management: Project
Assignment (a.y. 2025/2026)
1
General Indications
For the completion of the project you will need the following:
• A Relational Database Management System (RDBMS). Suggested: Post-
greSQL or SQLite
• A Document Database Management System (DDBMS). Suggested: Mon-
goDB
• A Graph Database Management System (GDBMS). Suggested: Neo4j
• A programming language. Suggested: Python
• Database drivers for the selected programming language. If using Python,
you can use the following: pg8000 (PostgreSQL), PyMongo (MongoDB),
neo4j Python driver (Neo4j). All these can be easily installed through
either pip or conda
• A Spark installation together with APIs for the selected programming
language. If using Python, you can simply install PySpark (notice, you
still need a local install of Java JDK 8)
• Suggested: GraphFrames, Pandas, numpy, scipy
The project can be completed either individually or in groups of 2 persons:
in all cases, all students submitting a project should know all the details about
the entire project.
Along with the software implementation of your project, you will need to
submit a report documenting your project (including implementation choices
and graphical visualizations, where appropriate), in PDF format.
Important: The maximum grade for the project assignment is 27/30: To
access the oral examination you need to obtain at least a total grade of 18. The
project must be submitted at least 5 working days before the given exam date.
12
Project Description
The aim of the project is to implement the data management component of a
city mobility platform, aimed at managing the short-term rental of shared
electric vehicles across different cities in Italy. The system must track four types
of data:
• Users
• Trips
• Stations
• Events generated during trips
These data must adhere to the following specifications:
• Users identify users of the mobility platform. Each user has a name, a
surname, a birthdate and a country of origin;
• Stations represent points of interest tracked by the mobility platform, in
which users can deposit or take the vehicles. Each station has a name, is
situated in a specific city, and has a maximum capacity of vehicles it can
store;
• Trips identify single, complete trips conducted by a registered user. Each
trip is associated with a user, with a start station and an end station, a
start time and an end time, as well as a total cost;
• Events represent events (zero or more) that can occur during each trip.
Each event is associated with a trip, a timestamp (describing when the
event happened), the type of the event (GPS, ERROR, BATTERY, DE-
LAY), and a value which describes the event.
2.1Part 1: Comparing the Relational and Document Mod-
els (max. 15 points)
2.1.1Data Modeling (max. 4 pts)
Design a database for the specific data management system. Specifically:
• Design a relational schema in an RDBMS;
• Design a document schema in a document-oriented NoSQL DBMS.
Compare and justify your proposed designs, in particular in regards to deci-
sions about embedding (including related data in the same relation/document
as the parent data) vs referencing (structuring related data in a separate rela-
tion/document and using foreign keys). You must provide both a description of
your design (in the report) as well as scripts (or similar resources) for the actual
implementation of the proposed designs.
22.1.2
Query Implementation (max. 8 pts)
You must implement the following queries for both of the proposed designs
(relational and document-based):
1. Return all trips with: user information, start and end station names;
2. Return all users with: number of trips performed, average trip duration;
3. Return all stations with: number of trips starting there, number of trips
ending there;
4. Return all trips that contain at least one event with type ERROR.
You must provide (in the report) a comparison of the efficiency of your imple-
mentation of the queries according to both designs (relational and document-
based), as well as scrips (or similar resources) for the actual implementation
of the queries. In your comparison, generate simulated data to populate your
schema, and evaluate the scalability of your implementations according to the
following parameters:
• Number of users: 1k, 10k, 50k
• Number of trips: 10k, 50k, 100k
• Number of events per trip: 0, 2, 5, 10
2.1.3
Schema Evolution (max. 2 pts)
Describe in your report how you would handle a future schema modification
requiring that all events of type BATTERY include an additional field ”bat-
tery level” (an integer, with values in [0, 100]). Provide a comparison of which
implementation of the data management system (relational or document-based)
would exhibit better evolvability in relation to the design you proposed.
2.1.4
Spark-based Implementation (max. 1 pt)
Provide a Spark-based implementation for Query 2 in the document-based im-
plementation of the data management system. Compare the Spark-based im-
plementation of the query with the in-database one. You must provide (in the
report) a comparison of the efficiency of your implementation of the query, as
well as scipts (or similar resources) for the Spark implementation. For the Spark
implementation you can adopt any solution of choice for the implementation,
including either or both methods that directly work on RDDs or higher-level
abstractions (e.g., Spark DataFrames). In your comparison, generate simulated
data to populate your schema, and evaluate the scalability of your implementa-
tions according to the following parameters:
• Number of users: 1k, 10k, 50k
• Number of trips: 10k, 50k, 100k
• Number of events per trip: 0, 2, 5, 10
32.2Part 2: Graph Model (max. 8 points)
2.2.1Query Implementation (max. 4 pts)
Design a graph-based data model with the following structure:
• Three types of nodes: USERS, TRIPS and STATIONS
• Three types of edges: PERFORMED (connecting users to trips), STARTS AT
(connecting trips to stations) and ENDS AT (connecting trips to stations)
Based on these schema, you must provide an implementation of the following
queries:
1. Given a user, find all stations reachable through their trips;
2. Find the 3-most important stations, based on the number of incoming and
outgoing trips.
You must provide (in the report) a discussion on the efficiency of your imple-
mentation of the queries, as well as scrips (or similar resources) for the actual
implementation of the queries. In your comparison, generate simulated data
to populate your schema, and evaluate the scalability of your implementations
according to the following parameters:
• Number of users: 1k, 10k, 50k
• Number of trips: 10k, 50k, 100k
• Number of events per trip: 0, 2, 5, 10
2.2.2
Spark-based Implementations (max. 4 pts)
Provide a Spark-based implementation of the following queries:
1. Find the 3-most important stations, based on the PageRank value for
stations. For the computation of PageRank, you can use the implemen-
tation in the GraphFrames library (see e.g., https://graphframes.io/
02-quick-start/02-quick-start.html);
2. Compute the connected components of the stations sub-graph. For the
computation of the connected components, you can use the implemen-
tation in the GraphFrames library (see e.g., https://graphframes.io/
04-user-guide/05-traversals.html#connected-components).
In your comparison, generate simulated data to populate your schema, and
evaluate the scalability of your implementations according to the following pa-
rameters:
• Number of users: 1k, 10k, 50k
• Number of trips: 10k, 50k, 100k
• Number of events per trip: 0, 2, 5, 10
42.3Partitioning and Replication Plan (max. 4 pts)
2.3.1Partitioning (max. 2 pt)
Assume the trip collection is partitioned either by user or by start station.
For each choice, describe how it would impact on the execution of the queries
(for both parts 1 and 2), especially focusing on which queries would benefit or
be negatively affected by the partitioning strategy. State which partitioning
strategy would you adopt and why.
2.3.2
Replication (max. 2 pt)
Assume the data about trips is replicated according to a single-leader, asyn-
chrnous replication mechanism with one primary replica and two secondary
replicas. Describe the effects on the implemented queries (for both parts 1 and
2) of what could happen if a query is served by a secondary replica, focusing in
particular on whether the results of the queries could be inconsistent.