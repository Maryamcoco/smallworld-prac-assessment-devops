variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "project_name" {
  type    = string
  default = "smallworld-api"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "azs" {
  type    = list(string)
  default = ["eu-west-1a", "eu-west-1b"]
}

variable "enable_nat_gateway" {
  type        = bool
  default     = false
  description = "Set true for real private-subnet egress (incurs hourly AWS NAT cost)."
}
