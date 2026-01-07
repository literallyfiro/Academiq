# AcademIQ

AcademIQ is an open-source platform for the creation and taking of programming tests.
Supports automatic grading for multiple programming languages, and runtime tests such as time and memory limits.

## Features

- User authentication with a registration application system (That means users can register, and admins can approve or
  deny those registrations)
- User roles (Admin, Test manager, Student)
- Test creation with description, time limit, programming language selection, and runtime test cases (time and memory
  limits, expected stdout)
- Test taking session with syntax highlighting (Using [Monaco](https://microsoft.github.io/monaco-editor/), the same
  editor used in VSCode)
- Automatic grading of submitted solutions (Using
  The [Hackerearth API](https://www.hackerearth.com/docs/wiki/developers/v4/))
- Admin dashboard for managing user registrations

## How to run it

1. Clone the repository
2. Modify the `docker-compose.yml` file to set your environment variables (Hackerearth API key, database credentials,
   etc.)
3. Run `docker compose up --build` to build and start the application
4. Access the application at `http://localhost:5000`

