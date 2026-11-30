# frozen_string_literal: true
# Mozaffari et al. (2026) Employee workload in NoSE path syntax (same format as rubis/.../workloads/rubis.rb).
# Text: appendix-query-scenarios.pdf §A of their repository; mix weights: their cost-model inputs operations_frequency_W1..W5.json with
# the key semantics of the notebook cost functions (GATE00 decision G3; W5 with the key-case fix of G9). Weights are per 100 operations.
# Every query returns ALL intervals of the relationship (no current-only filter); dates are half-open [from_date, to_date), sentinel 9999-01-01.
NoSE::Workload.new do
  Model 'employees'
  DefaultMix :w3

  Group 'Q1_EmployeesOfDepartment_Works', w1: 18, w2: 14, w3: 12, w4: 3, w5: 0 do
    Q 'SELECT employees.first_name, employees.last_name, works.from_date, works.to_date ' \
      'FROM employees.works.department WHERE department.dept_no = ? -- Q1'
  end

  Group 'Q2_ManagersOfDepartment_Manages', w1: 24, w2: 18, w3: 12, w4: 6, w5: 0 do
    Q 'SELECT employees.first_name, employees.last_name, manages.from_date, manages.to_date ' \
      'FROM employees.manages.department WHERE department.dept_no = ? -- Q2'
  end

  Group 'Q3_DepartmentsManagedByEmployee_Manages', w1: 24, w2: 22, w3: 10, w4: 4, w5: 0 do
    Q 'SELECT departments.dept_name, manages.from_date, manages.to_date ' \
      'FROM departments.manages.employee WHERE employee.emp_no = ? -- Q3'
  end

  Group 'Q4_DepartmentsOfEmployee_Works', w1: 34, w2: 26, w3: 16, w4: 7, w5: 0 do
    Q 'SELECT departments.dept_name, works.from_date, works.to_date ' \
      'FROM departments.works.employee WHERE employee.emp_no = ? -- Q4'
  end

  # U1 = update of class Employees: a new temporal instance of the temporal attribute Salaries (FU(Employees) in Definition 5)
  Group 'U1_NewSalaryOfEmployee', w1: 0, w2: 15, w3: 17, w4: 47, w5: 80 do
    Q 'INSERT INTO salaries SET id=?, salary=?, from_date=?, to_date=? AND CONNECT TO employee(?) -- U1'
  end

  # U2 = update of class Departments
  Group 'U2_RenameDepartment', w1: 0, w2: 5, w3: 33, w4: 33, w5: 20 do
    Q 'UPDATE departments SET dept_name=? WHERE departments.dept_no=? -- U2'
  end
end
