CREATE TABLE IF NOT EXISTS Departments (dept_no TEXT, dept_name TEXT, PRIMARY KEY (dept_no));
CREATE TYPE IF NOT EXISTS titles (
  titles TEXT,
  titles_StartTime DATE,
  titles_EndTime DATE
);
CREATE TYPE IF NOT EXISTS salaries (
  salaries INT,
  salaries_StartTime DATE,
  salaries_EndTime DATE
);
CREATE TABLE IF NOT EXISTS Employees (emp_no TEXT, titles set<frozen<titles>>, Employees_TimePoint DATE, last_name TEXT, birth_date DATE, salaries set<frozen<salaries>>, gender TEXT, first_name TEXT, PRIMARY KEY (emp_no));
CREATE TABLE IF NOT EXISTS Departments_Manages_Employees (emp_no TEXT, dept_no TEXT, Manages_StartTime DATE, Manages_EndTime DATE, dept_name TEXT, PRIMARY KEY (emp_no, dept_no, Manages_StartTime));
CREATE TABLE IF NOT EXISTS Employees_Manages_Departments (dept_no TEXT, emp_no TEXT, Manages_StartTime DATE, Manages_EndTime DATE, titles set<frozen<titles>>, Employees_TimePoint DATE, last_name TEXT, salaries set<frozen<salaries>>, first_name TEXT, gender TEXT, birth_date DATE, PRIMARY KEY (dept_no, emp_no, Manages_StartTime));
CREATE TABLE IF NOT EXISTS Departments_Works_Employees (emp_no TEXT, dept_no TEXT, Works_StartTime DATE, Works_EndTime DATE, dept_name TEXT, PRIMARY KEY (emp_no, dept_no, Works_StartTime));
CREATE TABLE IF NOT EXISTS Employees_Works_Departments (dept_no TEXT, emp_no TEXT, Works_StartTime DATE, Works_EndTime DATE, titles set<frozen<titles>>, Employees_TimePoint DATE, last_name TEXT, salaries set<frozen<salaries>>, first_name TEXT, gender TEXT, birth_date DATE, PRIMARY KEY (dept_no, emp_no, Works_StartTime));
