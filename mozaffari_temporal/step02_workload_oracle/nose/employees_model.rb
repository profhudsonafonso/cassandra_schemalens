# frozen_string_literal: true
# Employees (datacharmer/test_db) conceptual model in the NoSE model DSL (same format as rubis/.../models/rubis.rb).
# Temporal elements of the TUML (Mozaffari et al. 2026, MZF_CONTRACT.json) are explicit entities with [from_date, to_date):
#   salaries / titles  = temporal attributes of Employees (Dur=durable, Freq=intermittent)
#   works / manages    = temporal relationships Departments-Employees (LifespanCR *:*, Dur=durable, Freq=single at SF1)
# Sizes (rendered by workload02.py) are SF1 averages from step01_dataset/STAGE2_STATISTICS.json (text widths = mean UTF-8 length); counts are SF1 entity counts.
NoSE::Model.new do
  (Entity 'departments' do
    ID     'dept_no'
    String 'dept_name', 11
  end) * 9

  (Entity 'employees' do
    ID     'emp_no'
    String 'first_name', 6
    String 'last_name', 7
    Date   'birth_date'
    String 'gender', 1, count: 2
    Date   'hire_date'                 # TimePoint of the instantaneous/single temporal class (INFERRED, contract)
  end) * 300_024

  (Entity 'salaries' do
    ID      'id'
    Integer 'salary'
    Date    'from_date'
    Date    'to_date'
  end) * 2_844_047

  (Entity 'titles' do
    ID     'id'
    String 'title', 10, count: 7
    Date   'from_date'
    Date   'to_date'
  end) * 443_308

  (Entity 'works' do
    ID   'id'
    Date 'from_date'
    Date 'to_date'
  end) * 331_603

  (Entity 'manages' do
    ID   'id'
    Date 'from_date'
    Date 'to_date'
  end) * 24

  HasOne 'employee', 'salaries', 'salaries' => 'employees'
  HasOne 'employee', 'titles',   'titles'   => 'employees'
  HasOne 'employee', 'works',    'works'    => 'employees'
  HasOne 'department', 'works',  'works'    => 'departments'
  HasOne 'employee', 'manages',  'manages'  => 'employees'
  HasOne 'department', 'manages','manages'  => 'departments'
end
