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
CREATE TYPE IF NOT EXISTS Works_dept_no (
  dept_no TEXT,
  Departments_StartTime DATE,
  Departments_EndTime DATE
);
CREATE TYPE IF NOT EXISTS Manages_dept_no (
  dept_no TEXT,
  Departments_StartTime DATE,
  Departments_EndTime DATE
);
CREATE TABLE IF NOT EXISTS Employees (emp_no TEXT, gender TEXT, titles set<frozen<titles>>, salaries set<frozen<salaries>>, Works_dept_no set<frozen<Works_dept_no>>, first_name TEXT, last_name TEXT, Manages_dept_no set<frozen<Manages_dept_no>>, birth_date DATE, Employees_TimePoint DATE, PRIMARY KEY (emp_no));
CREATE TYPE IF NOT EXISTS Manages_emp_no (
  emp_no TEXT,
  Employees_StartTime DATE,
  Employees_EndTime DATE
);
CREATE TABLE IF NOT EXISTS Departments (dept_no TEXT, dept_name TEXT, Manages_emp_no set<frozen<Manages_emp_no>>, PRIMARY KEY (dept_no));
CREATE TABLE IF NOT EXISTS Employees_Works_Departments (dept_no TEXT, emp_no TEXT, Works_StartTime DATE, Works_EndTime DATE, Employees_TimePoint DATE, titles set<frozen<titles>>, salaries set<frozen<salaries>>, first_name TEXT, last_name TEXT, birth_date DATE, gender TEXT, PRIMARY KEY (dept_no, emp_no));
