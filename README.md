# 🏏 Turf Cricket Match Management System

A full-stack Cricket Match Management System built with React.js, Spring Boot, and MySQL. The application provides an interactive platform to create cricket teams, configure matches, manage toss decisions, record live scores, track player statistics, and maintain match history.

## 🚀 Features

* User registration and login
* Secure password handling
* Create custom cricket teams
* Add and manage players
* Save team profiles
* View saved teams
* Configure cricket matches
* Toss call and toss decision management
* Automatic batting and bowling team selection
* Live cricket scoring
* Ball-by-ball score tracking
* Runs and wickets management
* Wide and no-ball handling
* Free-hit management
* Overs and balls tracking
* Player batting statistics
* Player bowling statistics
* Undo last ball functionality
* Automatic innings transition
* Target score calculation
* Automatic match completion
* Match winner calculation
* Match tied result handling
* Final match result display
* Match history
* Scoreboard and player statistics
* REST API integration
* MySQL database integration
* Responsive React interface

## 🛠️ Tech Stack

### Frontend

* React.js
* JavaScript
* React Router

### Backend

* Java
* Spring Boot
* Spring Data JPA
* Spring Security
* REST APIs

### Database

* MySQL

### Tools

* VS Code
* Eclipse 
* Maven
* GitHub

## 📁 Project Structure

```text
turf/
│
├── my-react-app/
│   ├── public/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.jsx
│   ├── package.json
│   └── README.md
│
└── Turf/
    ├── src/
    │   ├── main/
    │   │   ├── java/
    │   │   │   └── com/example/Turf/
    │   │   │       ├── controller/
    │   │   │       ├── model/
    │   │   │       └── repository/
    │   │   └── resources/
    │   │       └── application.properties
    │   └── test/
    │
    └── pom.xml
```

## ⚙️ Backend Setup

Open the Spring Boot backend project in your IDE.

Configure the MySQL database in:

```text
src/main/resources/application.properties
```

Example:

```properties
spring.datasource.url=jdbc:mysql://localhost:3306/turf
spring.datasource.username=root
spring.datasource.password=YOUR_PASSWORD

spring.jpa.hibernate.ddl-auto=update
```

Make sure MySQL Server is running.

Run the Spring Boot application.

The backend provides REST API endpoints for:

* User authentication
* Team management
* Match setup
* Match scoring
* Match history
* Player statistics

## 💻 Frontend Setup

Open the React project:

```text
my-react-app
```

Install dependencies:

```bash
npm install
```

Start the React application:

```bash
npm start
```

The frontend will run on:

```text
http://localhost:3000
```

## 🗄️ Database

The application uses MySQL to store:

* User accounts
* Saved teams
* Cricket matches
* Player statistics
* Ball-by-ball logs

The Spring Boot backend uses Spring Data JPA to communicate with the database.

## 🔐 Security

* User passwords are securely encoded using BCrypt.
* Authentication is handled through Spring Security.
* Database credentials should not be committed to GitHub.
* Use environment-specific configuration for production deployments.

## 🔄 Application Flow

```text
React.js Frontend
        ↓
REST API
        ↓
Spring Boot Backend
        ↓
Spring Data JPA
        ↓
MySQL Database
```

## 🏏 Match Flow

```text
Login / Register
        ↓
Create or Select Team
        ↓
Configure Match
        ↓
Toss
        ↓
Select Batting / Bowling Team
        ↓
Live Scoring
        ↓
Ball-by-Ball Tracking
        ↓
Innings Completion
        ↓
Second Innings
        ↓
Winner Calculation
        ↓
Final Match Result
        ↓
Match History
```

## 🎯 Project Goal

The main goal of this project is to provide a simple and interactive cricket match management platform while demonstrating full-stack web development using React.js, Spring Boot, Spring Security, and MySQL.



⭐ Built as a full-stack cricket match management project.

