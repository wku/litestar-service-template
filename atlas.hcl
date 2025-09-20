env "local" {
  url = "postgres://app:app@postgres:5432/app?sslmode=disable"
  src = "file://migrations"
}
